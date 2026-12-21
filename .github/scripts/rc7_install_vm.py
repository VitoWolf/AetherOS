#!/usr/bin/env python3
"""Real Calamares wizard and independent boot on a new, isolated QA disk."""
import base64
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import time
from PIL import Image

ROOT=Path.cwd()
QA=ROOT/"qa"
OUT=QA/"install-evidence"
ISO=QA/"iso/Aether-OS-1.0.0-rc.7-amd64.iso"
DISK=QA/"fresh-install.qcow2"
spec=importlib.util.spec_from_file_location("control",ROOT/"build-tools/vm-control.py")
ctl=importlib.util.module_from_spec(spec)
spec.loader.exec_module(ctl)

def wait(fn,seconds,label):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        result=fn()
        if result:return result
        time.sleep(2)
    raise RuntimeError("Timed out: "+label)

class Guest:
    def __init__(self,name,vars=None):
        self.out=OUT/name
        self.out.mkdir(parents=True)
        self.n=0
        args=["python3","build-tools/test-vm.py","--mode","uefi","--output",str(self.out),
              "--disk",str(DISK),"--seconds","3300","--cpus","2","--memory","4096"]
        args+=["--iso",str(ISO)] if vars is None else ["--boot-installed","--firmware-vars",str(vars)]
        self.proc=subprocess.Popen(args)
        wait(lambda:(self.out/"qmp-commands").exists(),45,"QMP queue")
    def serial(self):
        if self.proc.poll() is not None:raise RuntimeError("VM stopped")
        p=self.out/"serial.log"
        return p.read_text(errors="replace") if p.exists() else ""
    def send(self,s):
        self.n+=1
        p=self.out/"serial-commands"/f"{self.n:04}.txt"
        tmp=p.with_suffix(".tmp")
        tmp.write_text(s+"\n")
        tmp.rename(p)
    def login(self):
        wait(lambda:"AETHER_SMOKE " in self.serial(),1000,"Live diagnostics")
        self.send("")
        wait(lambda:"aether login:" in self.serial(),120,"Live login")
        self.send("aether")
        wait(lambda:re.search(r"aether@aether[^\r\n]*\$",self.serial()),120,"Live shell")
    def shell(self,s,seconds=60):
        ident=f"{self.n+1:04}"
        b64=base64.b64encode(s.encode()).decode()
        cmd="printf '\\nINSTALL_%s %s\\n' 'QA_"+ident+"' \"$(printf '%s' '"+b64+"' | base64 -d | bash 2>&1 | base64 -w0)\""
        assert len(cmd)<3900
        self.send(cmd)
        m=wait(lambda:re.search(r"^INSTALL_QA_"+ident+r" ([A-Za-z0-9+/=]+)\r?$",self.serial(),re.M),seconds,"serial "+ident)
        return base64.b64decode(m.group(1),validate=True).decode(errors="replace")
    def qmp(self,ops):return ctl.execute(self.out,ops,timeout=45)
    def shot(self,name):
        p=self.out/(name+".ppm")
        self.qmp({"execute":"screendump","arguments":{"filename":str(p)}})
        with Image.open(p) as raw:im=raw.convert("RGB")
        im.save(p.with_suffix(".png"))
        p.unlink()
        return im
    def click(self,x,y):self.qmp(ctl.click(round(x),round(y)))
    def key(self,*keys):
        self.qmp([
            {"execute":"input-send-event","arguments":{"events":[ctl.key_event(k,True) for k in keys]}},
            {"execute":"aether-qa-delay","arguments":{"seconds":.12}},
            {"execute":"input-send-event","arguments":{"events":[ctl.key_event(k,False) for k in reversed(keys)]}},
            {"execute":"aether-qa-delay","arguments":{"seconds":.12}},
        ])
    def type(self,text):
        # Keep key presses/releases separated across guest USB polling intervals.
        for op in ctl.type_text(text):
            events=op["arguments"]["events"]
            self.qmp([
                {"execute":"input-send-event","arguments":{"events":[e for e in events if e["data"]["down"]]}},
                {"execute":"aether-qa-delay","arguments":{"seconds":.08}},
                {"execute":"input-send-event","arguments":{"events":[e for e in events if not e["data"]["down"]]}},
                {"execute":"aether-qa-delay","arguments":{"seconds":.06}},
            ])
    def shutdown(self):
        self.qmp({"execute":"system_powerdown"})
        self.await_shutdown()
    def await_shutdown(self):
        # Retry a lost guest request with genuine ACPI, never forced termination.
        try:
            code=self.proc.wait(timeout=90)
        except subprocess.TimeoutExpired:
            (self.out/"poweroff-retry.txt").write_text("ACPI retry after guest request timeout\n")
            try:
                self.qmp({"execute":"system_powerdown"})
            except Exception:
                if self.proc.poll() is None:raise
            code=self.proc.wait(timeout=300)
        assert code==0
        state=json.loads((self.out/"exit.json").read_text())
        assert state["qemu_exit_code"]==0 and state["error"] is None,state
        assert state["termination_reason"] in ("qemu_exit","serial_eof"),state
    def close(self):
        if self.proc.poll() is None:
            (self.out/"stop").touch()
            try:self.proc.wait(timeout=45)
            except subprocess.TimeoutExpired:
                self.proc.terminate()
                self.proc.wait(timeout=15)

ENV="""export XDG_RUNTIME_DIR=/run/user/$(id -u)
export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus
export DISPLAY="$(systemctl --user show-environment | sed -n 's/^DISPLAY=//p')"
export XAUTHORITY="$(systemctl --user show-environment | sed -n 's/^XAUTHORITY=//p')"
"""

def window(g,title,seconds=180):
    def probe():
        report=g.shell(ENV+"xwininfo -root -tree")
        matches=[l for l in report.splitlines() if '"'+title in l]
        if not matches:return None
        m=re.search(r"0x[0-9a-f]+",matches[-1])
        if not m:return None
        info=g.shell(ENV+"xwininfo -id "+m.group())
        values=[]
        for label in ("Absolute upper-left X","Absolute upper-left Y","Width","Height"):
            a=re.search(re.escape(label)+r":\s*(-?\d+)",info)
            if not a:return None
            values.append(int(a.group(1)))
        x,y,w,h=values
        if x>=0 and y>=0 and w>=200 and h>=90 and x+w<=1440 and y+h<=900:return values
    return wait(probe,seconds,title)

def click(g,box,fx,fy):
    x,y,w,h=box
    g.click(x+fx*w,y+fy*h)

def page(g,box,n,name,seconds=180):
    # Check the real active Calamares sidebar highlight before any next action.
    x,y,w,h=box
    def probe():
        im=g.shot("current-page")
        assert im.size==(1440,900)
        rows=[r for r in range(y+72,min(y+480,y+h))
              if all(max(abs(a-b) for a,b in zip(im.getpixel((x+xx,r)),(216,232,253)))<=6 for xx in (12,20,28))]
        if rows and abs((min(rows)+max(rows))/2-y-(106+39*n))<=19:
            im.save(g.out/(name+".png"))
            return True
    wait(probe,seconds,name)

def visible(im):
    pixels=list(im.resize((144,90)).getdata())
    return im.size==(1440,900) and len(set(pixels))>100 and sum(max(p)>32 for p in pixels)>len(pixels)*.20

def preinstall_ready(g,seconds=420):
    """Wait for actual desktop initialization, never restart guest services."""
    command=ENV+"""cat /run/aether-graphics-session
lsblk -dn -o NAME,TYPE,SIZE
if pgrep -x kwin_x11 >/dev/null; then echo GRAPHICS_X11; fi
for service in plasma-plasmashell aether-appearance aether-desktop-migration; do
    echo SERVICE=$service
    systemctl --user show "$service.service" -p ActiveState -p NRestarts -p Result -p ExecMainStatus
done
python3 -c 'import json,pathlib; assert json.loads((pathlib.Path.home()/".local/state/aether/desktop-v7.json").read_text())["version"] == "1.0.0-rc.7"' 2>/dev/null && echo migration-marker-present
p=$(systemctl --user show plasma-plasmashell.service -p MainPID --value)
if test "$p" -gt 0 && grep -zqx QT_QUICK_BACKEND=software /proc/$p/environ && grep -zqx QSG_RENDER_LOOP=basic /proc/$p/environ; then echo PLASMA_SOFTWARE_BACKEND; fi
"""
    def probe():
        report=g.shell(command)
        (g.out/"preinstall.txt").write_text(report)
        print("Preinstall readiness:",report,flush=True)
        assert "plasmax11.desktop" in report.splitlines(),report
        assert re.search(r"^vda\s+disk\s+24G$",report,re.M),report
        assert re.findall(r"^(\S+)\s+disk\s+",report,re.M)==["vda"],report
        services={}
        for section in report.split("SERVICE=")[1:]:
            name,*lines=section.splitlines()
            services[name]=dict(line.split("=",1) for line in lines if "=" in line)
        plasma=services.get("plasma-plasmashell",{})
        assert plasma.get("NRestarts")=="0",report
        assert plasma.get("ActiveState")!="failed" and plasma.get("Result")=="success",report
        for name in ("aether-appearance","aether-desktop-migration"):
            props=services.get(name,{})
            assert props.get("ActiveState")!="failed" and props.get("Result")=="success",report
            if props.get("ActiveState")!="inactive" or props.get("ExecMainStatus")!="0":return None
        if plasma.get("ActiveState")!="active" or plasma.get("ExecMainStatus")!="0":return None
        if not {"migration-marker-present","GRAPHICS_X11","PLASMA_SOFTWARE_BACKEND"}<=set(report.splitlines()):return None
        return report
    return wait(probe,seconds,"stable Plasma and completed desktop migration")

def launch_installer(g):
    # The previous artifact showed the actual desktop icon selected, but no
    # dialog after two separately queued mouse clicks. Activate it with Return.
    g.click(60,75)
    g.shot("installer-selected")
    g.key("ret")
    try:
        box=window(g,"Installa Aether OS",45)
        (g.out/"installer-launch.txt").write_text("Desktop shortcut activated by Return\n")
        return box
    except RuntimeError as exc:
        if str(exc)!="Timed out: Installa Aether OS":raise
    g.shot("installer-shortcut-timeout")
    # Use the same shipped, unprivileged application entry as KDE if keyboard
    # focus did not activate it. Never pass --account-mode or call pkexec
    # directly: the user-facing account chooser and installer stay in the loop.
    status=g.shell(ENV+"""entry=/usr/share/applications/org.aetheros.Installer.desktop
cat "$entry"
if pgrep -af '[a]ccount-choice.py|[/]usr/bin/aether-installer|[/]usr/bin/calamares' ; then
    echo INSTALLER_ALREADY_RUNNING
elif grep -Fxq 'Exec=/usr/bin/aether-installer' "$entry" && test -x /usr/bin/aether-installer; then
    nohup /usr/bin/aether-installer </dev/null > /tmp/aether-qa-launch.log 2>&1 &
    echo INSTALLED_DESKTOP_EXEC_STARTED
else
    echo INSTALLER_ENTRY_INVALID
fi
""")
    (g.out/"installer-launch.txt").write_text(status)
    print("Installer launch:",status,flush=True)
    assert ("INSTALLED_DESKTOP_EXEC_STARTED" in status.splitlines() or
            "INSTALLER_ALREADY_RUNNING" in status.splitlines()),status
    try:
        return window(g,"Installa Aether OS",180)
    except RuntimeError:
        g.shot("installer-launch-failure")
        diagnostic=g.shell(ENV+"cat /tmp/aether-qa-launch.log 2>&1; xwininfo -root -tree; pgrep -af '[a]ccount-choice.py|[/]usr/bin/aether-installer|[/]usr/bin/calamares' || true")
        (g.out/"installer-launch-diagnostic.txt").write_text(diagnostic)
        print(diagnostic,flush=True)
        raise

def main():
    assert os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted" and not DISK.exists()
    subprocess.run(["qemu-img","create","-f","qcow2",str(DISK),"24G"],check=True)
    live=Guest("live")
    try:
        live.login()
        preinstall_ready(live)
        wait(lambda:visible(live.shot("live-desktop")),120,"rendered Live desktop")
        choice=launch_installer(live)
        live.shot("account-choice")
        click(live,choice,.095,.57)
        click(live,choice,.866,.895)
        wizard=window(live,"Aether OS Installer",240)
        assert wizard[2]>=1000 and wizard[3]>=650,wizard
        def next_page():
            # Calamares shows the sidebar before its asynchronous checks finish.
            # The captured disabled button is blue-grey; enabled is near white.
            x,y,w,h=wizard
            def ready():
                im=live.shot("next-readiness")
                px=round(x+.873*w)
                py=round(y+.966*h)
                samples=[im.getpixel((px+dx,py+dy)) for dx in (-20,20) for dy in (-8,8)]
                return all(min(p)>=245 for p in samples)
            wait(ready,300,"enabled Calamares Next button")
            live.shot("next-enabled")
            click(live,wizard,.873,.966)
        for n,name in enumerate(("welcome","locale","keyboard")):
            page(live,wizard,n,name)
            next_page()
        page(live,wizard,3,"partition-before")
        click(live,wizard,.198,.115)
        time.sleep(3)
        page(live,wizard,3,"partition-erase-plan")
        next_page()
        page(live,wizard,4,"users-before")
        for fy,value in ((.079,"Aether QA"),(.179,"aetherqa"),(.279,"aetherqa")):
            click(live,wizard,.275,fy)
            live.key("ctrl","a")
            live.type(value)
        page(live,wizard,4,"users-filled")
        next_page()
        page(live,wizard,5,"summary")
        next_page()
        modal=window(live,"Continue with Installation",90)
        live.shot("confirmation-disposable-disk")
        click(live,modal,.62,.76)
        page(live,wizard,6,"installing")
        page(live,wizard,7,"finished",2100)
        live.shot("calamares-finished")
        click(live,wizard,.96,.966)
        time.sleep(5)
        # Request an orderly guest shutdown via the authenticated Live shell.
        # Do not force QEMU to exit: retain the existing clean-exit assertions.
        # Verify the Live user's unattended poweroff authorization first.
        # If unavailable, keep the genuine ACPI fallback and its exit checks.
        privilege=live.shell("sudo -n true && echo LIVE_POWEROFF_AUTHORIZED || echo LIVE_POWEROFF_DENIED")
        (live.out/"poweroff-authorization.txt").write_text(privilege)
        if "LIVE_POWEROFF_AUTHORIZED" in privilege.splitlines():
            live.send("sudo -n sync; sudo -n systemctl poweroff --no-block")
            (live.out/"poweroff-method.txt").write_text("guest-systemd\\n")
            live.await_shutdown()
        else:
            (live.out/"poweroff-method.txt").write_text("qmp-acpi-fallback\\n")
            live.shutdown()
    finally:live.close()
    guest=Guest("installed",live.out/"OVMF_VARS.fd")
    try:
        # vm-control queues even one QMP command as a list of responses.
        responses=guest.qmp({"execute":"query-block"})
        assert isinstance(responses,list) and len(responses)==1,responses
        blocks=responses[0]
        assert isinstance(blocks,list) and all(isinstance(b,dict) for b in blocks),blocks
        (guest.out/"block-devices.json").write_text(json.dumps(blocks,indent=2))
        assert not any(b.get("inserted",{}).get("file","").endswith(".iso") for b in blocks)
        assert any(b.get("inserted",{}).get("file")==str(DISK) for b in blocks)
        wait(lambda:visible(guest.shot("installed-display")),600,"installed graphical login")
        time.sleep(45)
        for i in range(3):
            guest.key("alt","f2")
            time.sleep(3)
            guest.type("touch /home/aetherqa/aether-qa-installed-session")
            guest.key("ret")
            time.sleep(5)
        for i in range(6):
            assert visible(guest.shot(f"installed-stable-{i}")),"installed display not visible"
            time.sleep(10)
        # Request normal poweroff from the installed graphical user session,
        # just as a desktop user would. No forced QEMU termination is allowed.
        guest.key("alt","f2")
        time.sleep(3)
        guest.type("systemctl poweroff")
        guest.key("ret")
        (guest.out/"poweroff-method.txt").write_text("installed-session-systemd\n")
        guest.await_shutdown()
    finally:guest.close()

if __name__=="__main__":main()

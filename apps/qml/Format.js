.pragma library

function known(value) { return value !== undefined && value !== null && value !== "" && isFinite(Number(value)); }
function number(value, decimals, unit) {
    if (!known(value)) return "—";
    return Number(value).toLocaleString(Qt.locale("it_IT"), "f", decimals || 0) + (unit ? " " + unit : "");
}
function gib(mib) { return known(mib) ? number(Number(mib) / 1024, 1, "GB") : "—"; }
function hours(value) {
    if (!known(value) || Number(value) <= 0) return "—";
    var minutes = Math.round(Number(value) * 60);
    return Math.floor(minutes / 60) + " h " + (minutes % 60) + " min";
}
function uptime(seconds) {
    if (!known(seconds)) return "—";
    var hours = Math.floor(seconds / 3600);
    var days = Math.floor(hours / 24);
    return (days ? days + " g " : "") + (hours % 24) + " h " + Math.floor(seconds % 3600 / 60) + " min";
}
function profile(value) {
    var names = {ultra: "Ultra Endurance", efficiency: "Efficienza", balanced: "Bilanciato", performance: "Prestazioni"};
    return names[value] || "Non disponibile";
}
function source(value) {
    return value === "battery" ? "A batteria" : value === "ac" ? "Alimentazione collegata" : "Alimentazione non rilevata";
}
function batteryState(value) {
    var names = {Discharging:"In uso", Charging:"In carica", Full:"Carica completa", "Not charging":"Carica sospesa", Unknown:"Stato non disponibile"};
    return names[value] || value || "Stato non disponibile";
}

function restart(value) {
    var names = {reboot:"Riavvio richiesto", session:"Rientro nella sessione consigliato", app:"Riapri le applicazioni", none:"Nessun riavvio richiesto", unknown:"Nessuna richiesta rilevata"};
    return names[value] || "Verifica del riavvio non disponibile";
}
function date(value) {
    if (!value) return "Data non disponibile";
    var d = new Date(value);
    return isNaN(d.getTime()) ? String(value) : d.toLocaleString(Qt.locale("it_IT"), "dd MMM yyyy · HH:mm");
}
function operation(value) {
    var names = {upgrade:"Aggiornamento pacchetti", refresh:"Indice aggiornamenti", snapshot:"Snapshot del sistema", "clean-cache":"Pulizia cache", "remove-snapshot":"Rimozione snapshot"};
    return names[value] || value || "Operazione di sistema";
}
function operationStatus(value) {
    var names = {success:"Completata", succeeded:"Completata", completed:"Completata", failed:"Non completata", running:"In corso", pending:"In attesa", interrupted:"Interrotta"};
    return names[value] || value || "Stato non disponibile";
}

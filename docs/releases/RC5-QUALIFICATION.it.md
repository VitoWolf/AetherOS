# Aether OS 1.0.0-rc.5 — qualifica del candidato Preview

Sorgente esatto: 57da8970fe4c7ae94e6af0db5092b62f7053e086.

Le cinque esecuzioni GitHub Actions vincolate al candidato sono concluse con successo:
- [Compilazione pacchetti e 334 test](https://github.com/VitoWolf/AetherOS/actions/runs/49639483190).
- [Compilazione immagine](https://github.com/VitoWolf/AetherOS/actions/runs/49639483378).
- [Avvio BIOS e UEFI, X11 software, stabilità Plasma](https://github.com/VitoWolf/AetherOS/actions/runs/49639700307).
- [OTA RC4→RC5, rollback esplicito, recupero automatico e conservazione dati di prova](https://github.com/VitoWolf/AetherOS/actions/runs/49639953481).
- [Installer reale, avvio senza ISO, sessione utente e verifica offline](https://github.com/VitoWolf/AetherOS/actions/runs/50030694425).

Il gate ha verificato le identità degli artifact originali, i due report di avvio, la corrispondenza dei sei DEB effettivi con il test OTA, i cinque marker seriali e il risultato dell'installazione dell'identica ISO.

Limiti: prove virtuali QEMU, non certificazione hardware fisico; repository OTA locale firmato con chiave temporanea su fixture RC4; non è una prova di perdita fisica di alimentazione. La modalità grafica software ha effetti ridotti. L'accesso senza password è stato verificato in un'installazione personale di prova. Il trasporto HTTPS pubblico e la firma di produzione restano compito della pipeline ufficiale successiva. RC5 è una release candidate, non la versione 1.0.0 stabile.

Identità verificate:

{
  "source": "57da8970fe4c7ae94e6af0db5092b62f7053e086",
  "image_artifact": 16928116331,
  "image_digest": "sha256:e7b1521b41e54fc17b6446879e371b1701b01dcabec8eb8b17ea4701c000cf49",
  "package_artifact": 16925954718,
  "package_digest": "sha256:dcf53d07daf115bb80e1a9cc8a79b222ac8b316dbd1067ea9325211df3d80756",
  "assets": {
    "iso": {
      "Aether-OS-1.0.0-rc.5-amd64-packages.tsv": {
        "sha256": "9e281584f01206a7f9725bf69d9bfed1dca42b6b86ef601b05ef7055651fb585",
        "size": 71101
      },
      "Aether-OS-1.0.0-rc.5-amd64-provenance.json": {
        "sha256": "2f401c72c89302f9ebdda63404af352a87d4255f959cd12acaff904ddf000ce7",
        "size": 2002
      },
      "Aether-OS-1.0.0-rc.5-amd64.iso": {
        "sha256": "62b3818b0032589212886cb41983a9eea1353932b559dab5a3e51c765ea6319f",
        "size": 1618997248
      },
      "Aether-OS-1.0.0-rc.5-amd64.iso.sha256": {
        "sha256": "49fb59ae625b8a4084e241874fa301ad5ca02ddfccef95e21949ab030dbc0ac4",
        "size": 97
      }
    },
    "debs": {
      "PACKAGE-VALIDATION.json": {
        "sha256": "71a626f005c3824bb243988a963fde7ea9f458a4bb0992a5e49e96967567a8ea",
        "size": 2502
      },
      "SHA256SUMS": {
        "sha256": "b2b06692067f64c642a52e6f1111bdc04e4336aeeedc7e9018e93971779d6074",
        "size": 605
      },
      "aether-control_1.0.0~rc5_amd64.deb": {
        "sha256": "59761bbcdab81bb0eae52a487e19ee90c06931c7415f34bb3567fc92174e48dc",
        "size": 314964
      },
      "aether-desktop_1.0.0~rc5_all.deb": {
        "sha256": "fadfdbfcebb2697e8c741902bd2a8031f599c1f62ee33058b1f0004ea44d5a95",
        "size": 76548
      },
      "aether-power_1.0.0~rc5_all.deb": {
        "sha256": "90a77faeba72a9471c7adf72e255bc9ca5ca2833362b94a57628ab56db171049",
        "size": 74492
      },
      "aether-release_1.0.0~rc5_all.deb": {
        "sha256": "64b0f510bfd057e47e58ba45c704cfd9fd279d18ee7f40965b074114354beb12",
        "size": 15088
      },
      "aether-runtime_1.0.0~rc5_all.deb": {
        "sha256": "319e3fb47b5672477611eae1dffaa2b0598129dff71004571c0ab3e31370e6ea",
        "size": 12516
      },
      "aether-update_1.0.0~rc5_all.deb": {
        "sha256": "30f17395191482f04d8dd218f1bc98dd575737b4c9b54db5f9a1221e2d6fb869",
        "size": 25500
      }
    }
  },
  "evidence": {
    "bios": {
      "artifact_id": 16928257094,
      "digest": "sha256:f489826b15dabf39e8c0fca47dfadc3819a43d4301e98d9c1d02f4989b701647"
    },
    "uefi": {
      "artifact_id": 16928396699,
      "digest": "sha256:e159a557892832220923baaa65faf55bdab0f6ae3a9f692b6c2a7f3f86a90740"
    },
    "ota": {
      "artifact_id": 16927202382,
      "digest": "sha256:834f8f396edd6b72dd7ea193a27a950e92664fe3e4bf80cb7756b2018b3d41f5"
    },
    "install": {
      "artifact_id": 17107087087,
      "digest": "sha256:91c2591dc1afc28e35de0a4197d7f8a952182d20efc41bff6286b236d0644a07"
    }
  }
}

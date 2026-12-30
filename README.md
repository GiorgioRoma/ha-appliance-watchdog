# Appliance Watchdog

Integrazione personalizzata per Home Assistant 2026.12. Ogni configurazione associa una presa a un sensore di potenza in W o kW. È possibile aggiungere più apparecchi, ciascuno con soglie, manutenzione, notifiche e contatori propri.

## Installazione manuale

Copia `custom_components/appliance_watchdog` in `/config/custom_components/`, riavvia Home Assistant e aggiungi **Appliance Watchdog** da **Impostazioni → Dispositivi e servizi → Aggiungi integrazione**. Ripeti per ogni apparecchio.

## Installazione con HACS

Aggiungi [https://github.com/GiorgioRoma/ha-appliance-watchdog](https://github.com/GiorgioRoma/ha-appliance-watchdog) ai repository personalizzati di HACS con categoria **Integrazione**. Installa **Appliance Watchdog**, riavvia Home Assistant e aggiungi l’integrazione da **Dispositivi e servizi**.

## Primo avvio

Seleziona **Solo osservazione**. Controlla che l’entità Watchdog riporti i watt attesi durante i normali cicli del frigorifero. Puoi usare come manutenzione lo stesso `input_boolean` già associato all’automazione del frigorifero.

Per ogni apparecchio scegli la presa, la potenza e il tempo di basso consumo adatti al suo ciclo normale.

Le altre impostazioni iniziali sono 5 minuti a presa spenta, 80 minuti prima dell’allarme di telemetria e due tentativi per ciascun contatore. Le notifiche compaiono in Home Assistant e possono essere inoltrate a entità `notify` selezionate.

Per il passaggio al controllo attivo, disabilita l’automazione preesistente che comanda la stessa presa. Attiva prima **Riaccendi presa spenta**. La modalità **Riaccendi e riavvia per basso consumo** consente anche il ciclo di spegnimento e riaccensione.

Il watchdog salva l’obbligo di riaccensione prima di inviare lo spegnimento. Dopo un riavvio di Home Assistant riprende il ripristino rispettando il tempo minimo configurato. Una presa irraggiungibile viene ricontrollata al ritorno della connessione. Se i tentativi si esauriscono con presa spenta, riaccendila manualmente e verifica il frigorifero. La manutenzione sospende nuovi interventi. Un ripristino già registrato viene portato a termine.

La conferma di ripartenza richiede una lettura recente, aggiornata dopo la riaccensione, superiore alla soglia impostata. La potenza è un indicatore di funzionamento. Per verificare la temperatura serve un sensore dedicato.

## Test locali

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=custom_components/appliance_watchdog python3 -m unittest discover -s tests -v
```

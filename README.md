# Appliance Watchdog

Integrazione personalizzata per Home Assistant 2026.12. Una sola pagina gestisce più apparecchi. Ogni apparecchio associa una presa a un sensore di potenza in W o kW e ha soglie, manutenzione, notifiche e contatori propri.

## Installazione manuale

Copia `custom_components/appliance_watchdog` in `/config/custom_components/`, riavvia Home Assistant e aggiungi **Appliance Watchdog** da **Impostazioni → Dispositivi e servizi → Aggiungi integrazione**.

## Installazione con HACS

Aggiungi [https://github.com/GiorgioRoma/ha-appliance-watchdog](https://github.com/GiorgioRoma/ha-appliance-watchdog) ai repository personalizzati di HACS con categoria **Integrazione**. Installa **Appliance Watchdog**, riavvia Home Assistant e aggiungi l’integrazione da **Dispositivi e servizi**.

## Primo avvio

1. In **Impostazioni → Dispositivi e servizi → Integrazioni**, aggiungi **Appliance Watchdog** una volta.
2. Apri **Appliance Watchdog** e scegli **Aggiungi apparecchio**. Associa la presa e il sensore di potenza. Ripeti dalla stessa pagina per gli altri apparecchi.
3. Dal menu del singolo apparecchio puoi configurare modalità, soglie e notifiche, oppure rimuoverlo. Prima di rimuoverlo verifica che la presa sia accesa e che il sensore riporti `restore_pending: false`.

Le configurazioni create prima della versione 0.2.0 continuano a funzionare come voci singole. Per ricrearne una sotto la voce centrale, rimuovi prima la relativa voce precedente con la presa accesa e il ripristino concluso. Il nuovo apparecchio parte in sola osservazione.

Seleziona **Solo osservazione**. Controlla che **Potenza monitorata** mostri i watt attesi durante i normali cicli del frigorifero. Nei dettagli del sensore trovi l’entità sorgente selezionata. Una misura assente, scaduta o con unità diversa da W o kW risulta indisponibile.

Per ogni apparecchio scegli la presa, la potenza e il tempo di basso consumo adatti al suo ciclo normale.

Le altre impostazioni iniziali sono 5 minuti a presa spenta, 80 minuti prima dell’allarme di telemetria e due tentativi per ciascun contatore. Le notifiche compaiono in Home Assistant e possono essere inoltrate a entità `notify` selezionate.

Per il passaggio al controllo attivo, disabilita l’automazione preesistente che comanda la stessa presa. Attiva prima **Riaccendi presa spenta**. La modalità **Riaccendi e riavvia per basso consumo** consente anche il ciclo di spegnimento e riaccensione.

Il watchdog salva l’obbligo di riaccensione prima di inviare lo spegnimento. Dopo un riavvio di Home Assistant riprende il ripristino rispettando il tempo minimo configurato. Una presa irraggiungibile viene ricontrollata al ritorno della connessione. Se i tentativi si esauriscono con presa spenta, riaccendila manualmente e verifica il frigorifero. La manutenzione sospende nuovi interventi. Un ripristino già registrato viene portato a termine.

La conferma di ripartenza richiede una lettura recente, aggiornata dopo la riaccensione, superiore alla soglia impostata. La potenza è un indicatore di funzionamento. Per verificare la temperatura serve un sensore dedicato.

## Pausa per manutenzione

L’integrazione crea un interruttore **Pausa per manutenzione** per ogni apparecchio. Lo trovi tra le sue entità in Home Assistant e puoi aggiungerlo alla dashboard.

Accendilo prima di togliere corrente di proposito, ad esempio per pulire o sbrinare un frigorifero. Controlla prima che il sensore Watchdog riporti `restore_pending: false`. Dopo aver ripristinato la corrente, spegni la pausa.

La pausa sospende i nuovi interventi. Una riaccensione già programmata viene completata. Lo stato della pausa viene conservato al riavvio di Home Assistant.

Se una versione precedente usava già un helper esterno, la pausa si attiva quando è acceso uno dei due interruttori. Puoi scollegare l’helper dalle opzioni per usare soltanto quello dell’integrazione.

## Test locali

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=custom_components/appliance_watchdog python3 -m unittest discover -s tests -v
```

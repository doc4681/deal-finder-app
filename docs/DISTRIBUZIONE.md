# Mettere l'app su iPhone senza Xcode

Per installare un'app su iPhone in modo "normale" Apple richiede un account sviluppatore e una firma: nessuno può farlo al posto tuo.

## Passaggi inevitabili (una volta sola)
1. Iscriversi all'Apple Developer Program (99 USD/anno, serve un Apple Account con autenticazione a due fattori). Senza iscrizione si può installare solo con Xcode su un Mac.
2. In App Store Connect: creare l'app con bundle ID `ch.dealfinder.DealFinder` e creare una chiave API (Utenti e accessi > Integrazioni > App Store Connect API): si ottengono Issuer ID, Key ID e un file `.p8`.
3. Nel repo GitHub (Settings > Secrets and variables > Actions) creare i secret:
   `APPLE_TEAM_ID`, `ASC_KEY_ID`, `ASC_ISSUER_ID`, `ASC_KEY_P8` (contenuto del file .p8).
4. Actions > TestFlight > Run workflow. La build compare in TestFlight; sull'iPhone installi l'app TestFlight e accetti l'invito.

Il workflow `testflight.yml` non è ancora stato provato con un account reale: al primo run potrebbero servire ritocchi.

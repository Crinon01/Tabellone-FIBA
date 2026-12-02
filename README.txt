========================================================================
 TABELLONE SEGNAPUNTI BASKETBALL FIBA v8 - DEPLOYMENT CLOUD & LOCALE
========================================================================

FLUSSO D'INGRESSO E AUTENTICAZIONE:
----------------------------------
All'apertura del sito apparirà un piccolo riquadro centrale che chiede di scegliere il ruolo:

1. ENTRO COME SPETTATORE (Pulsante Blu):
   - Porta direttamente alla pagina del Tabellone per Spettatori.
   - Mostra nomi squadre, punteggi a 7 segmenti LED, cronometro, shot clock 24s/14s,
     falli di squadra con barre e badge BONUS, timeout e freccia di possesso.
   - NON MODIFICABILE (Modalità Lettura).

2. ENTRO COME ADMIN (Password: 1234):
   - Inserendo la password "1234" si accede alla Consolle Amministratore.
   - Permette di modificare in tempo reale:
     * Nomi squadre (Casa e Ospiti)
     * Punteggio (+1, +2, +3, -1)
     * Cronometro di gara e Quarto (Avvia/Pausa, Reset 10:00/5:00, +/- Quarto)
     * Shot clock 24s / 14s
     * Falli di squadra e Timeout
     * Possesso palla e Colori dello sfondo bicolore
     * Pulsante Sirena per riprodurre il suono su tutti i dispositivi

SINCRONIZZAZIONE IN TEMPO REALE:
--------------------------------
Ogni modifica effettuata dall'Admin viene inviata al server host (Render.com),
che aggiorna lo stato centrale e sincronizza in meno di 500ms tutti i dispositivi
collegati (sia Admin che Spettatori).
========================================================================

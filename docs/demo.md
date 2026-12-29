# Demo (7 minute)

**Înainte:** două ferestre de browser (student și administrator), o poză reală, un PDF redenumit în `fals.jpg`, Application Insights deschis. Pornește aplicația cu câteva minute înainte. Rulează deployment-ul cu `FAULT_INJECTION=true`.

| Timp | Ce faci | Ce se vede |
|---|---|---|
| 0:00 | **Administrator:** deschide de 4 ori `/diagnostic/eroare/` | pagina de eroare 500; alerta are nevoie de câteva minute, de aceea începi cu ea |
| 0:30 | **Student:** trimite `fals.jpg` | „Fișierul nu este o imagine validă”; sesizarea nu se salvează |
| 1:15 | **Student:** trimite poza reală | „În procesare”, apoi miniatura |
| 2:15 | **Administrator:** mută sesizarea în „În lucru”, cu comentariu | statusul și istoricul |
| 3:00 | **Student:** reîncarcă pagina | statusul nou și comentariul |
| 3:30 | **Student:** deschide adresa unei sesizări a altcuiva | 404 |
| 4:00 | Application Insights → Logs | interogările de mai jos |
| 5:30 | Monitor → Alerts și emailul | alerta 5xx declanșată |

Repetă demo-ul în Azure cu o zi înainte și păstrează capturi de ecran ca rezervă.

## Interogări (Log Analytics)

```kusto
// Evenimentele aplicației și ale funcției, împreună
AppTraces
| where TimeGenerated > ago(1h)
| where Message has_any ("ticket_created", "ticket_rejected", "thumbnail_created", "status_changed")
| project TimeGenerated, AppRoleName, Message
| order by TimeGenerated desc
```

```kusto
// Cereri, erori și durata percentilei 95
AppRequests
| where TimeGenerated > ago(1h)
| summarize cereri = count(), erori = countif(toint(ResultCode) >= 500), p95_ms = percentile(DurationMs, 95) by bin(TimeGenerated, 5m)
| render timechart
```

Log-urile apar cu o întârziere de câteva minute.

## Întrebări probabile

**De ce coadă și nu apel direct?** Utilizatorul nu așteaptă procesarea, iar dacă funcția e oprită mesajele rămân în coadă și se procesează mai târziu.

**Ce se întâmplă dacă același mesaj e livrat de două ori?** Nimic rău. Funcția suprascrie aceeași miniatură și setează aceeași stare, deci e idempotentă.

**Unde sunt parolele?** În Key Vault. Aplicația le citește cu Managed Identity. Pentru storage nu există parolă deloc, pentru că accesul prin chei e dezactivat.

**Cum ajunge aplicația la o bază de date fără acces public?** App Service iese prin `snet-app` (integrare VNet), iar DNS-ul privat rezolvă numele serverului la un IP din VNet.

**De ce este IP-ul tău permis în Key Vault?** Terraform scrie secretele de pe acel IP. Accesul cere în plus autentificare și rol.

**Cum scalezi?** Plan mai mare sau mai multe instanțe. Aplicația nu ține stare locală: sesiunile sunt în PostgreSQL, iar pozele în Blob. Următorul pas ar fi mutarea funcției pe un plan separat.

**Cum verifici că un fișier e imagine?** Îl decodez complet cu Pillow; extensia și Content-Type trimise de browser nu contează.

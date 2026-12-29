# CampusFix: specificație și arhitectură

## 1. Specificație

**Problema.** Defecțiunile din facultate se raportează verbal sau pe grupuri; nu există evidență și nimeni nu știe ce s-a rezolvat.

**Utilizatori**
- **Student:** creează sesizări cu poză și le urmărește doar pe ale lui.
- **Administrator:** vede toate sesizările, le filtrează și le schimbă statusul.

**Funcționalități**
1. Cont, autentificare și două roluri.
2. Sesizare cu titlu, sală, categorie, descriere și poză (JPG/PNG/WEBP, maximum 5 MB).
3. Miniatură generată asincron, fără metadate EXIF (deci fără GPS).
4. Status: nouă → în lucru → rezolvată, cu posibilitate de redeschidere și istoric (cine, când, comentariu).
5. Căutare și filtrare.

## 2. High-level design

```mermaid
flowchart LR
  U[Browser] -->|HTTPS| W[Aplicația web<br/>Django]
  W -->|poza originală| B[(Blob Storage)]
  W -->|sesizări, conturi| D[(PostgreSQL)]
  W -->|mesaj JSON| Q[[Storage Queue]]
  Q -->|declanșează| F[Procesare poze<br/>Azure Function]
  F <-->|original / miniatură| B
  F -->|starea pozei| D
  W -.->|telemetrie| I[Application Insights]
  F -.->|telemetrie| I
```

Browserul vorbește doar cu aplicația web. Aplicația și funcția nu se apelează direct: comunică prin coadă, deci funcția poate fi oprită fără ca trimiterea sesizărilor să se blocheze.

## 3. Deployment view

```mermaid
flowchart TB
  U[Browser] -->|HTTPS 443| WEB
  subgraph RG[Resource group: rg-campusfix]
    subgraph PLAN[App Service Plan B1 Linux]
      WEB[App Service<br/>web]
      FUNC[Azure Functions<br/>procesare poze]
    end
    subgraph VNET[VNet 10.20.0.0/16]
      APP[snet-app<br/>ieșirea aplicațiilor]
      PG[(snet-db<br/>PostgreSQL)]
      PE[snet-endpoints<br/>private endpoints]
    end
    ST[(Storage Account<br/>Blob + Queue)]
    KV[Key Vault]
    MON[Application Insights<br/>Log Analytics + alerte]
  end
  WEB --> APP
  FUNC --> APP
  APP -->|5432| PG
  APP -->|443| PE
  PE --> ST
  PE --> KV
  WEB -.-> MON
  FUNC -.-> MON
```

| Zonă | Servicii | Configurare |
|---|---|---|
| Compute | App Service, Azure Functions | același plan B1; Python 3.12; health check pe `/healthz` |
| Storage | PostgreSQL Flexible Server, Blob, Queue | containere private; LRS; backup 7 zile la baza de date |
| Networking | VNet, 3 subrețele, 3 private endpoints, DNS privat, NSG | baza de date și storage-ul nu au acces public; NSG permite doar 5432/443 din `snet-app` |
| Security | Managed Identity, RBAC, Key Vault, TLS | câte o identitate per componentă; cheile contului de storage sunt dezactivate |
| Observabilitate | Application Insights, Log Analytics, 2 alerte | 5xx (metrică) și poză eșuată definitiv (log) |

**Drepturi minime**

| Identitate | Drepturi |
|---|---|
| `id-campusfix-web` | scrie în `photos`, citește `thumbnails`, trimite mesaje în coadă, citește secrete |
| `id-campusfix-func` | Blob și Queue pe tot contul (cerute de runtime-ul Functions), citește secrete |

**Cum se face deployment-ul.** `scripts/deploy.sh` rulează `terraform apply`, împachetează codul și îl publică cu `az`. App Service instalează dependențele, iar `startup.sh` aplică migrările și pornește Gunicorn. GitHub Actions rulează testele și `terraform validate` la fiecare push.

## 4. Sequence diagram: trimiterea unei sesizări

```mermaid
sequenceDiagram
  actor S as Student
  participant W as Web (Django)
  participant B as Blob Storage
  participant D as PostgreSQL
  participant Q as Storage Queue
  participant F as Azure Function
  S->>W: POST formular + poză
  W->>W: validează câmpurile și conținutul pozei
  alt date invalide
    W-->>S: 422 și mesajul de eroare
  else date valide
    W->>B: salvează poza originală
    W->>D: tranzacție: sesizare + istoric
    W->>Q: mesaj (ticket_id, blob_name)
    W-->>S: redirect la sesizare, poza "în procesare"
    Q->>F: declanșează funcția
    F->>B: citește originalul
    F->>B: scrie miniatura
    F->>D: photo_state = ready
    S->>W: pagina se reîncarcă la 3 s
    W->>D: citește sesizarea
    W->>B: citește miniatura
    W-->>S: miniatura
  end
```

Dacă funcția eșuează, coada reîncearcă de 3 ori. Apoi mesajul ajunge în `photo-uploaded-poison`, sesizarea e marcată „procesare eșuată” și se declanșează alerta 2.

## 5. Decizii

| Decizie | De ce | Alternativa respinsă |
|---|---|---|
| Procesare asincronă prin coadă | răspuns rapid, reîncercări automate, vârfurile de trafic se absorb | miniatură în cererea HTTP: utilizatorul așteaptă, iar o eroare pierde sesizarea |
| Storage Queue | un singur consumator, mesaje mici; vine cu contul de storage | Service Bus: topicuri și ordonare de care nu avem nevoie |
| PostgreSQL | date relaționale și tranzacții (sesizare + istoric) | Cosmos DB: fără avantaj la acest model |
| Poze în Blob, nu în baza de date | cost mai mic, baza de date rămâne mică | coloană binară |
| App Service, nu VM | fără administrarea sistemului de operare; HTTPS inclus | VM: patch-uri, certificate și scalare manuale |
| Functions pe același plan B1 | cost fix și o singură integrare VNet | Consumption: scalare la zero, dar configurare de rețea separată |
| Pozele trec prin aplicație | storage-ul rămâne privat și accesul se verifică la fiecare cerere | URL-uri SAS: ar cere storage accesibil public |
| Poză → bază de date → coadă | un rând nu indică niciodată spre o poză inexistentă | ordinea inversă |

## Testare

- **20 de teste** pentru aplicația web: validare, acces, tranziții de status, storage sau coadă indisponibile.
- **5 teste** pentru funcție: redimensionare, rotație, metadate, reîncercare, mesaje eșuate.
- **Scenariul complet în browser**, local, cu PostgreSQL și emulatorul Azurite.

## Limitări cunoscute

- Oricine își poate crea cont; nu se verifică adresa instituțională. Următorul pas: autentificare cu Microsoft Entra ID.
- Nu există limitare a încercărilor de autentificare.
- O singură instanță și o singură zonă de disponibilitate; dacă aceasta cade, aplicația e indisponibilă.
- Web-ul și funcția împart planul B1, deci multe poze simultan pot încetini site-ul.
- Funcția scrie direct în tabelul aplicației, deci cele două depind de aceeași schemă și folosesc același cont de bază de date.
- Dacă trimiterea în coadă eșuează, reluarea se face manual: `python manage.py requeue_pending`.
- Starea Terraform este locală și conține parole; în echipă ar sta într-un backend remote.

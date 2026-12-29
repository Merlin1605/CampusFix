# CampusFix

Aplicație web pentru raportarea defecțiunilor din facultate. Studentul trimite o sesizare cu poză, administratorul o rezolvă, iar studentul vede statusul.

| Director | Conținut |
|---|---|
| `web/` | Aplicația Django (App Service) |
| `functions/` | Procesarea pozelor (Azure Functions, pornită de coadă) |
| `infra/` | Toată infrastructura, în Terraform |
| `scripts/deploy.sh` | Deployment complet: infrastructură + cod |
| `docs/arhitectura.md` | Specificație, design, deployment view, sequence diagram, decizii și limite |
| `docs/demo.md` | Scenariul de demo, interogările pentru log-uri, întrebări probabile |

## Rulare locală

Ai nevoie doar de Docker Desktop.

```bash
docker compose up --build
```

Deschide http://localhost:8000. Administrator: `admin` / `admin-local`. Contul de student îl creezi din aplicație.

## Teste

Cu `docker compose` pornit:

```bash
docker compose exec web python manage.py test
docker compose exec worker sh -c "python -m unittest -v"
```

## Deployment în Azure

Cel mai simplu din [Azure Cloud Shell](https://shell.azure.com) (Bash), unde `az` și `terraform` sunt deja instalate.

1. Află regiunile permise. Abonamentele Azure for Students acceptă doar câteva:
   ```bash
   az policy assignment list --query "[].parameters.listOfAllowedLocations.value" -o json
   ```
2. Lansează:
   ```bash
   LOCATION=<regiune> ALERT_EMAIL=<email> FAULT_INJECTION=true ./scripts/deploy.sh
   ```
   Terraform arată planul și cere `yes`. Durează aproximativ 15-25 de minute, mai ales din cauza PostgreSQL.
3. După modificări de cod: `./scripts/deploy.sh code`.

**Costuri:** App Service B1, PostgreSQL și endpoint-urile private se taxează cât timp există. La final: `terraform -chdir=infra destroy` (cere aceleași variabile `TF_VAR_*`) sau `az group delete -n rg-campusfix`.

Fișierul `infra/terraform.tfstate` conține parole. Este în `.gitignore`; nu îl publica și nu îl șterge cât timp resursele există.

### Probleme frecvente

| Simptom | Cauză și rezolvare |
|---|---|
| `RequestDisallowedByAzure` | Regiunea nu e permisă. Alege alta din pasul 1. |
| PostgreSQL „location is restricted” | Regiunea nu oferă PostgreSQL pentru abonamentul tău. Încearcă altă regiune permisă. |
| 403 la scrierea secretelor | IP-ul s-a schimbat (în Cloud Shell, la o sesiune nouă) sau rolul nu s-a propagat. Rulează din nou scriptul. |
| Aplicația nu pornește | `az webapp log tail -g rg-campusfix -n <nume>` |

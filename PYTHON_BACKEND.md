# MovieSphere Python Backend

Proiectul ruleaza ca aplicatie Python/FastAPI. Backendul, resursele SQL si frontendul
static sunt in folderul `moviesphere`.

## Rulare

1. Instaleaza dependintele:

```powershell
pip install -r requirements.txt
```

2. Configureaza conexiunea PostgreSQL prin variabile de mediu:

```powershell
$env:DB_URL="postgresql://localhost:5432/movies"
$env:DB_USERNAME="postgres"
$env:DB_PASSWORD="postgres"
```

3. Porneste backendul:

```powershell
python -m moviesphere
```

Aplicatia ruleaza implicit pe `http://localhost:8081` si pastreaza rutele `/api/...`
folosite de frontend.

## Initializare baza de date

Pentru a recrea schema si datele demo la pornire, seteaza:

```powershell
$env:MOVIESPHERE_INIT_DB="true"
python -m moviesphere
```

Logica din fostele proceduri si triggere PL/pgSQL este transpusa in Python: validari,
recalculare rating, analiza sentiment, audit clienti si generare recomandari.

## Structura cod

- `moviesphere/app.py` creeaza aplicatia FastAPI si monteaza frontendul static.
- `moviesphere/api/routes/` contine routerele FastAPI, separate pe resurse.
- `moviesphere/database/` contine conexiunea la PostgreSQL si initializarea bazei.
- `moviesphere/services/` contine logica de business transpusa din PL/pgSQL.
- `moviesphere/schemas/` contine modelele Pydantic pentru requesturi.
- `moviesphere/core/` contine configurare si tratarea erorilor.

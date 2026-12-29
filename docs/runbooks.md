# Operations Runbooks & Postmortem Note

## Deploy
```powershell
docker compose -f infra/docker-compose.yml up -d --build
docker compose -f infra/docker-compose.yml ps
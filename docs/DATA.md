# Local data files

## `data/servers.json`

Remote server inventory (demo only). Mode `0600` when the OS allows.

```json
[
  {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "display_name": "Prod web 01",
    "host": "10.0.0.5",
    "port": 22,
    "username": "deploy",
    "password": "stored-in-plaintext-for-demo"
  }
]
```

The **local** machine is not stored here; it is injected in code as id `local` with no SSH password.

## `data/auth.json`

Admin password hash (see Phase 2). Never commit real credentials.
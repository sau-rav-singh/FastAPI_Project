## Pincode Lookup API

This is a FastAPI service in the repository workspace. It uses
`fastapi-service-core` for application setup, request logging, and JSON logs.
Its example endpoint is `GET /health`.

The server runs without Uvicorn's file-watching reloader by default. Set
`RELOAD=true` to enable auto-reload during development.

Use the repository's project generator and
[Add a service](../../README.md#add-a-service) instructions to create another
service with the same setup.

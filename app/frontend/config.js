// The one place the API address is set. The real server serves this front end from "/" and the API from "/api",
// so the default needs no change. The mock server (mock/server.mjs) serves the same address.
// To point at another server, change apiBase here (for example "http://localhost:8000/api").
window.CA_CONFIG = { apiBase: "/api" };

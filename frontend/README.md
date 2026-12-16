# DocCite frontend

This is the React and Vite interface for DocCite. It lets you upload and manage PDFs, ask questions, and follow answer citations to their source passages.

## Development

Use Node.js 20.19 or newer (or 22.12 or newer):

```bash
npm ci
VITE_API_URL=http://127.0.0.1:8000 npm run dev
```

Run the FastAPI backend and PostgreSQL database separately. The backend setup and Docker Compose commands are in the [project README](../README.md).

## Commands

- `npm run dev` starts the Vite development server.
- `npm run lint` checks the JavaScript and JSX files with ESLint.
- `npm run build` creates the production bundle in `dist/`.
- `npm run preview` serves the production bundle locally.

The production Docker image builds the bundle with Node and serves it with Nginx. Nginx forwards `/api` requests to the backend.

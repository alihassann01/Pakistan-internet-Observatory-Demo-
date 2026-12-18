# Publish the dashboard on Render

The Docker build bundles the React frontend with the FastAPI API. Render runs a
single web service from the repository root. The first startup seeds seven
modeled scenarios into a new, server-side SQLite database.

1. Push the deployment source to an empty Git repository.
2. In Render, create a Blueprint and select that repository. The included
   `render.yaml` selects the Free plan. Alternatively, create a Web Service
   with the Docker runtime, Free plan, and health check path `/healthz`.
3. Open the service URL and verify the map, Compare, Evaluation, and Quick Test.
   Live IODA uses the public feed, with a fallback if a previous fetch exists.

The Free service can sleep after inactivity. Local SQLite changes, including
Quick Test submissions, can disappear when the free instance restarts or sleeps.
The hosted demo accepts Quick Test inputs with consent and disables bulk ingestion.

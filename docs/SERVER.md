# Run Pocket Scribe on a server

For a home server or a Kubernetes cluster. On a Windows PC, use [the setup](INSTALL.md) instead.

```mermaid
flowchart LR
  P([You, in a browser]) -->|HTTPS| S[Sign-in<br/>Google or a gateway]
  S --> L{On the list?}
  L -->|yes| W[Pocket Scribe<br/>port 8766]
  L -->|no| X[Refused]
  W --> D[(One data volume:<br/>recordings, documents,<br/>backups, speech model)]
  W -.->|only if you chose one| AI[AI: your key, or a model<br/>on your network]
  classDef who fill:#e8ecf2,stroke:#56637a,color:#2a3549
  classDef door fill:#fbe3cd,stroke:#ea7a1e,color:#2a3549
  classDef app fill:#d9e6f7,stroke:#3b6fb5,color:#2a3549
  classDef data fill:#d8efdf,stroke:#2e8b57,color:#2a3549
  classDef ai fill:#fbe3e0,stroke:#d23f35,color:#2a3549
  class P who
  class S,L,X door
  class W app
  class D data
  class AI ai
```

## Look first

With Docker, this opens made-up recordings on `http://localhost:8766`, on this machine only and without sign-in:

```bash
docker compose -f compose.yaml -f compose.demo.yaml up
```

![Pocket Scribe with made-up recordings](images/document-light.webp)

Never put the demo on a public address.

## What you need

- A server with 4 GB of free memory (8 GB is better) and about 20 GB of disk. `amd64` and `arm64` both work.
- An address with HTTPS, such as `https://scribe.example.com`.
- Internet for the first recording: the speech model (1.6 GB) is downloaded once. On a small server choose a smaller one in **Settings › Speech**.

## Sign-in

Nobody gets in until all of this is set. Until then the page names the setting that is missing.

1. Choose the address. Pocket Scribe answers to that host name only.
2. Choose how people sign in:
   - **Google** (or another OpenID Connect provider): make an OAuth client of the type "Web application" with the redirect address `https://scribe.example.com/signin/callback`. Keep its client ID and secret.
   - **A gateway** that signs people in for you, such as Cloudflare Access: note its certificates address, the application's audience tag and its issuer. The gateway's signature is checked on every request.
3. List the email addresses that may come in. An empty list lets nobody in. Everyone on the list sees all recordings.

A sign-in lasts 24 hours. The list is checked on every request, so taking an address off it and restarting shuts that person out. To sign out, open `/signin/out`.

## Settings

All of them come from the environment. Put secrets in `server.env` (Compose) or a Kubernetes Secret, never in the repository.

| Name | For |
|---|---|
| `KTSCRIBE_PUBLIC_URL` | The address people open |
| `KTSCRIBE_ALLOWED_EMAILS` | Who may sign in, with commas between |
| `KTSCRIBE_OIDC_CLIENT_ID`, `KTSCRIBE_OIDC_CLIENT_SECRET` | Google or OpenID Connect sign-in |
| `KTSCRIBE_OIDC_ISSUER` | A provider other than Google |
| `KTSCRIBE_GATEWAY_JWKS_URL`, `_AUDIENCE`, `_ISSUER` | A gateway, instead of the three above |
| `KTSCRIBE_GATEWAY_HEADER` | The header the gateway signs, if it isn't Cloudflare's |
| `KTSCRIBE_SESSION_KEY` | 32 random characters or more. Without it everyone signs in again after a restart |
| `KTSCRIBE_SESSION_HOURS` | How long a sign-in lasts (24) |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY` | Your own AI key. Choose the AI in **Settings › AI** |
| `TZ` | The time zone of the nightly jobs, such as `Europe/London` |

To make a session key: `openssl rand -hex 32`.

## With Docker Compose

1. Get `compose.yaml` and `server.env.example` from the repository.
2. Copy `server.env.example` to `server.env`, fill it in, and make it readable by you only (`chmod 600 server.env`).
3. Start it:

   ```bash
   docker compose --env-file server.env up -d
   ```

4. `docker compose ps` shows `healthy` within a minute.

The page is published on the server itself, at `127.0.0.1:8766`. Put your HTTPS proxy in front of it, or set `KTSCRIBE_DOMAIN` to a domain that points at the server and add `--profile https` to get one with a certificate. Let your proxy pass large uploads.

**Update:** change the version in `compose.yaml`, or set `KTSCRIBE_IMAGE`, and run the same command. **Go back:** the same, with the version before. Your data stays in the `data` volume.

## With Kubernetes

1. Make the Secret from a file of `NAME=value` lines, then delete the file or keep it somewhere safe:

   ```bash
   kubectl create secret generic pocket-scribe --from-env-file=pocket-scribe.env
   ```

   It takes `KTSCRIBE_OIDC_CLIENT_ID`, `KTSCRIBE_OIDC_CLIENT_SECRET`, `KTSCRIBE_SESSION_KEY` and the AI keys you use.
2. Write your `values.yaml`:

   ```yaml
   ingress:
     enabled: true
     className: nginx                                   # your ingress class
     host: scribe.example.com
     tlsSecret: scribe-tls
     annotations:
       nginx.ingress.kubernetes.io/proxy-body-size: "0" # recordings are large
   signIn:
     allowedEmails: [you@example.com]
   secrets: [pocket-scribe]
   env:
     TZ: Europe/London
   ```

3. Install the chart from the [release](https://github.com/nikhilgs817/pocket-scribe/releases/latest):

   ```bash
   helm install pocket-scribe pocket-scribe-2.5.0.tgz -f values.yaml
   ```

| Later | Command |
|---|---|
| Update | `helm upgrade pocket-scribe pocket-scribe-<new version>.tgz -f values.yaml` |
| Go back | `helm rollback pocket-scribe` |
| Remove | `helm uninstall pocket-scribe`. The data volume stays; delete it yourself when you're sure |

Without `ingress.enabled` there is no public address at all. One copy runs, and the old one stops before the new one starts, so two never write to the same recordings. Every release is tried in a new cluster first: install, a spoken recording, restart, backup and restore, upgrade and roll back.

## Back up

The nightly backup and its monthly test run on a server too, in the [Automation Hub](OPERATIONS.md#backup-and-restore). They hold the texts and settings, not the videos, and they are on the same volume. Back the volume up elsewhere as well, or you lose both with the disk.

## What is different on a server

- **Phone recordings** don't arrive by themselves. They come through Google Drive for desktop, which needs a PC. Add the file on the page.
- **Update** isn't in the Automation Hub. You update the image, as above.
- **Command Center and AI Bridge** work on the same PC only.
- **A model on your network** works if the server can reach it: in **Settings › AI** give its address.
- **Keys** come from the server's secret store, not from the page.

## Something is wrong

| What you see | What to do |
|---|---|
| "Set KTSCRIBE_…" | That setting is missing. Set it and restart |
| A page that refuses the address | Open it under exactly the host name in `KTSCRIBE_PUBLIC_URL`. The proxy must pass the host name on |
| Google says "redirect_uri_mismatch" | The redirect address in the OAuth client must be your address with `/signin/callback` |
| You are signed in but refused | Your address isn't in `KTSCRIBE_ALLOWED_EMAILS` |
| An upload stops with 413 | The proxy limits the size. See the annotation above |
| The container is stopped while it listens to a recording | Not enough memory. Give it more, or choose a smaller model in **Settings › Speech** |
| Anything else | `docker compose logs app`, or `kubectl logs deploy/pocket-scribe` |

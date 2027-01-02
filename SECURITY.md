# Security

## Report a problem

Please report it privately: on GitHub, open **Security › Report a vulnerability** in this repository. If you don't see that button, open an issue that says only that you have a security report, and you'll be asked for the rest. Leave real recordings, keys and addresses out of the report. Say which version you have, what you did and what happened.

Only the newest release gets fixes.

## What protects your recordings

| Where | What |
|---|---|
| On a PC | The page listens on `127.0.0.1` only and refuses any other host name, so a web page you visit can't reach it |
| On a server | Nobody gets in until sign-in is set up whole. Every request is checked against the list of people. The address for tools (`/mcp`) doesn't exist there. The container runs without root and can write only to its data volume |
| Command Center | It controls the app through `/mcp`, on the same computer, with a token from the credential store |
| Keys | In the computer's credential store, or the server's secret store. Never in a file, a log or the page |
| The phone | It can see only the Drive files it made itself (`drive.file`) |
| Updates | Downloaded over HTTPS and checked against the release's `SHA256SUMS.txt`. The files aren't signed |

## What it doesn't protect

- Recordings are not encrypted by the app. Use disk encryption on the PC or the server.
- Everyone on a server's list sees all recordings. It is made for one person or a small team that shares them.
- With an API key, the transcript and screenshots go to the company you chose.

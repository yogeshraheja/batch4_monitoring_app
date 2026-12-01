# Demo Server Monitoring — Requirements

## 1. Purpose

A small local web app so internal teams can see Linux server health without logging in to each machine. It shows near real-time CPU, memory, network throughput, and listening ports.

This is a demo. It runs only on the computer where it is started. It is not a production monitoring platform.

## 2. Problem

Operators currently open a shell on each server to check memory, CPU, network usage, and which ports are listening. That is slow when several hosts are involved, and it requires shell access for every check.

## 3. Users

Readers are internal L1, L2, and L3 staff in infrastructure and application development. They all use the same read-only monitoring screens.

For this demo there is one shared sign-in (`admin`). Separate L1, L2, and L3 accounts are out of scope.

## 4. Goals

- Show CPU, memory, network throughput, and listening ports for this machine and for Linux servers added by an admin.
- Refresh those figures about every 5 seconds.
- Keep monitoring screens read-only.
- Let the signed-in admin add and remove remote servers.
- Sign in with username `admin` and a password stored only as a hash.
- Start the app locally with a short setup.

## 5. Tech stack

- Python 3
- Flask
- Server-rendered HTML pages
- One stylesheet for a clear, card-based layout
- A small amount of page script so metrics refresh without a full reload

No separate frontend framework. No database server. Persist demo data in local files next to the app.

## 6. What the user can do

### 6.1 Sign in

- Unauthenticated visitors see only the sign-in page.
- Username is `admin`.
- The password is checked against a hash in a local config file. The plain password is not stored.
- Demo default password is `admin`. On first run the app writes the hash if the config file is missing.
- A successful sign-in starts a session. Sign-out ends it.
- There is no registration, no second user, and no password change in the UI.

### 6.2 Read-only monitoring

After sign-in, the user gets:

1. **Dashboard** — one card per server, including this machine. Each card shows the display name, reachability, CPU percent, memory percent, and current network throughput (in and out).
2. **Server detail** — the same rates plus memory used and total, and a table of listening ports (port, protocol, bind address, process name when the host provides it).

Rules:

- Metrics refresh about every 5 seconds while the page is open.
- Charts are optional. Large numbers and simple bars are enough if they stay readable.
- Monitoring pages have no controls that change a server or its metrics.
- If a remote host cannot be reached, that card shows the error and the rest of the dashboard still loads.
- This machine is always listed. It is not removed.

### 6.3 Add a Linux server

A signed-in admin can open **Add server** and submit:

| Field | Required | Notes |
| --- | --- | --- |
| Display name | Yes | Label on the dashboard |
| Hostname or IP | Yes | SSH target |
| SSH port | Yes | Default 22 |
| SSH username | Yes | Account used for metric commands |
| SSH password | Yes | Stored in a local file so the app can reconnect |

On save, the app checks that the host answers SSH and returns the metric commands. A failed check does not add the server; the form shows the error.

The new server appears on the dashboard and is polled with the others.

### 6.4 Remove a server

The admin can remove an added server from the inventory. The UI asks for confirmation. Removal stops polling and deletes the saved connection. The local machine cannot be removed.

Connection details cannot be edited. To change them, remove the server and add it again.

## 7. How metrics are collected

**This machine.** Read CPU, memory, network counters, and listening ports locally. Do not use SSH for the host that runs the app.

**Added servers.** Open SSH with the saved username, password, and port, then run a short set of read-only commands for the same four signals. Close the session after the sample. Derive network throughput from two samples about 5 seconds apart.

Collection for one host must not block the others. A timeout or authentication failure is shown on that host only.

SSH passwords sit in the local inventory file because the demo must log in again. Restrict that file to the user running the app. This storage is acceptable only for the local demo.

## 8. Pages

| Page | Who | Behavior |
| --- | --- | --- |
| Sign in | Public | Username and password form |
| Dashboard | Signed in | All servers, summary metrics, link to detail, link to add, remove on added servers |
| Server detail | Signed in | CPU, memory, network, listening ports, 5-second refresh |
| Add server | Signed in | Form in section 6.3 |

Visual style: calm background, clear type, one card per server, obvious status (up or unreachable), and enough spacing that L1 staff can scan it quickly. Use a single CSS file. The app must be usable in a desktop browser on this machine.

## 9. Local setup

Run these steps on the machine where Cursor is open:

1. Create a virtual environment and install dependencies from `requirements.txt` (Flask and an SSH client library).
2. Start the Flask app bound to `127.0.0.1` and a single port (default `5000`).
3. Open `http://127.0.0.1:5000` and sign in as `admin` / `admin`.

The app creates its config and inventory files on first run. No reverse proxy, no systemd unit, and no external database.

## 10. Acceptance checks

- Visiting the app while signed out shows the sign-in page.
- `admin` with the demo password opens the dashboard. A wrong password does not.
- The dashboard lists this machine with CPU, memory, and network values that change on the next refresh.
- Adding a reachable Linux host with valid SSH details makes that host appear and show the same four signals, including listening ports on its detail page.
- A bad password or unreachable host shows an error and does not create a card with fake healthy data.
- Removing an added host drops it from the dashboard. This machine remains.
- Metric pages do not offer edits to CPU, memory, network, or port data.

## 11. Out of scope

Alerts, history retention, disks, load average, uptime, process kill, shell access, user management, password change, editing a saved server, Windows hosts, and any deployment beyond this computer.

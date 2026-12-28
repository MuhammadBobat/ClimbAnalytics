#!/usr/bin/env bash
# Start the ClimbAnalytics app: one command.   app/start.sh        (then open http://127.0.0.1:8765)
# Settings (all optional): PORT (default 8765), CLIMB_APP_DATA (default app/data), CLIMB_APP_VENV (default ~/venvs/climbanalytics-app),
# CLIMB_PIPELINE_PYTHON (default ~/venvs/climbanalytics-np232/bin/python), OPEN_BROWSER=1 to open the page.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
VENV="${CLIMB_APP_VENV:-$HOME/venvs/climbanalytics-app}"
PORT="${PORT:-8765}"
PIPE="${CLIMB_PIPELINE_PYTHON:-$HOME/venvs/climbanalytics-np232/bin/python}"

fail() { echo "start.sh: $1" >&2; exit 1; }
[ -x "$VENV/bin/python" ] || fail "app venv not found at $VENV. See app/README.md, section 'Install'."
[ -x "$PIPE" ] || fail "pipeline python not found at $PIPE (see app/README.md)."
command -v ffmpeg >/dev/null || fail "ffmpeg not found (brew install ffmpeg)."
"$VENV/bin/python" -c "import fastapi, uvicorn, multipart, reportlab" 2>/dev/null || fail "fastapi, uvicorn, python-multipart or reportlab missing in $VENV (pip install -r app/requirements.txt)."
[ -e validation/weights/yolov8l-pose.pt ] || echo "start.sh: warning: validation/weights/yolov8l-pose.pt is missing. Uploads will fail at the pose stage (DECISIONS.md D-050)." >&2
[ -e validation/weights/yolov8n.pt ] || echo "start.sh: warning: validation/weights/yolov8n.pt is missing. The empty-wall check may show Unknown. See app/README.md, Needs." >&2

# offline running (job 9, DECISIONS.md D-100): no model library reaches the network; the same switches are set again by
# the server (app/backend/offline.py) for itself and every subprocess. A missing model file stops a stage with its name.
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 YOLO_OFFLINE=1 YOLO_AUTOINSTALL=false
[ "${OPEN_BROWSER:-0}" = "1" ] && (sleep 2; open "http://127.0.0.1:$PORT" 2>/dev/null || true) &
echo "ClimbAnalytics app on http://127.0.0.1:$PORT   (Ctrl+C to stop; data in ${CLIMB_APP_DATA:-app/data})"
exec "$VENV/bin/python" -m uvicorn app.backend.server:get_app --factory --host 127.0.0.1 --port "$PORT" --log-level warning

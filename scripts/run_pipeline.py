import logging  # Structured timestamped logging
import os  # Environment variable access
import smtplib  # Outgoing SMTP email client
import ssl  # Encrypted SSL socket context
import subprocess  # Run ETL scripts as isolated subprocesses
import sys  # Interpreter path, CLI flags, stdout, and exit codes
import traceback  # Full exception tracebacks for crash alerts
from datetime import datetime  # Generate unique run IDs
from email.message import EmailMessage  # Build structured email messages
from pathlib import Path  # Cross-platform filesystem paths


# ================= 1. DIRECTORY SETUP =================
BASE_DIR = Path(__file__).resolve().parent.parent  # Project root (two levels above this script)
SCRIPTS_DIR = BASE_DIR / "scripts"
RAW_DIR = BASE_DIR / "raw_source"
CLEANED_DIR = BASE_DIR / "cleaned_data"
LOGS_DIR = BASE_DIR / "logs"
LOG_FILE = LOGS_DIR / "pipeline.log"

for folder in (RAW_DIR, CLEANED_DIR, LOGS_DIR):
    folder.mkdir(parents=True, exist_ok=True)


# ================= 2. LOAD .env FILE =================
env_file = BASE_DIR / ".env"
if env_file.exists():
    for line in env_file.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(
            key.strip(),
            val.strip().strip('"').strip("'"),
        )


# ================= 3. EMAIL ALERT CONFIGURATION =================
ALERT_EMAIL = "deepesh.jha881@gmail.com"
SENDER_EMAIL = os.getenv("SMTP_USER", "").strip() or ALERT_EMAIL
SMTP_APP_PASSWORD = os.getenv("SMTP_APP_PASSWORD", "").replace(" ", "")
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465


# ================= 4. LOGGING CONFIGURATION =================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, mode="a", encoding="utf-8"),  # Append to preserve run history
        logging.StreamHandler(sys.stdout),  # Mirror logs to console
    ],
)
logger = logging.getLogger("revops_pipeline")


def send_alert_email(subject: str, body: str) -> None:
    """Send an email alert via Gmail SMTP SSL when a pipeline failure occurs."""
    if not SMTP_APP_PASSWORD:
        logger.warning(
            "Email alert skipped (SMTP_APP_PASSWORD is not set in .env) | %s",
            subject,
        )
        return

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = SENDER_EMAIL
    msg["To"] = ALERT_EMAIL
    msg.set_content(body)

    try:
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=context, timeout=20) as server:
            server.login(SENDER_EMAIL, SMTP_APP_PASSWORD)
            server.send_message(msg)
        logger.info("Alert email sent successfully -> %s", ALERT_EMAIL)
    except Exception as mail_exc:
        # Log email delivery issues without masking the original pipeline status
        logger.error("Failed to send alert email: %s", mail_exc)


def count_files(folder: Path) -> int:
    """Count files inside a directory (ignoring subfolders)."""
    return sum(1 for p in folder.iterdir() if p.is_file())


def run_step(script_name: str) -> None:
    """Execute a single pipeline script in an isolated subprocess with fail-fast behavior."""
    script_path = SCRIPTS_DIR / script_name
    if not script_path.exists():
        raise FileNotFoundError(f"Script not found: {script_path}")

    logger.info("START -> %s", script_name)
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}  # Prevent Windows console encoding crashes

    result = subprocess.run(
        [sys.executable, str(script_path)],
        cwd=str(BASE_DIR),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,  # Stop pipeline immediately on non-zero exit code
    )

    if result.stdout.strip():
        logger.info("%s stdout:\n%s", script_name, result.stdout.strip())
    if result.stderr.strip():
        logger.warning("%s stderr:\n%s", script_name, result.stderr.strip())

    logger.info("SUCCESS -> %s", script_name)


def main() -> None:
    """Orchestrate the FinTech RevOps ETL pipeline end to end."""
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    generate_data = "--generate" in sys.argv  # Regenerate raw data only when explicitly requested

    logger.info("=" * 60)
    logger.info("PIPELINE RUN START | run_id=%s", run_id)
    logger.info("Pre-run count | raw_source=%d", count_files(RAW_DIR))

    steps = []
    if generate_data:
        steps.append("generate_messy_data.py")
    steps.extend(["clean_data.py", "load_to_mysql.py"])

    try:
        for step in steps:
            run_step(step)

        logger.info(
            "PIPELINE RUN COMPLETED | run_id=%s | cleaned_files=%d",
            run_id,
            count_files(CLEANED_DIR),
        )

    except subprocess.CalledProcessError as exc:
        failed_script = (
            Path(exc.cmd[1]).name
            if isinstance(exc.cmd, (list, tuple)) and len(exc.cmd) > 1
            else str(exc.cmd)
        )
        stdout_text = (exc.stdout or "").strip()
        stderr_text = (exc.stderr or "").strip()
        exit_code = exc.returncode or 1

        logger.error("FAILED -> %s (exit code=%s)", failed_script, exit_code)
        if stdout_text:
            logger.error("stdout:\n%s", stdout_text)
        if stderr_text:
            logger.error("stderr:\n%s", stderr_text)

        send_alert_email(
            subject=f"[RevOps FAILED] {failed_script} failed | {run_id}",
            body=(
                f"The FinTech RevOps Pipeline encountered a step failure.\n\n"
                f"Run ID: {run_id}\n"
                f"Failed Script: {failed_script}\n"
                f"Exit Code: {exit_code}\n\n"
                f"Error (stderr - last 2000 chars):\n{stderr_text[-2000:] or 'N/A'}\n\n"
                f"Output (stdout - last 1000 chars):\n{stdout_text[-1000:] or 'N/A'}\n\n"
                f"Full Log File: {LOG_FILE}"
            ),
        )
        sys.exit(exit_code)

    except Exception as exc:
        tb_text = traceback.format_exc()
        logger.exception("PIPELINE CRASHED: %s", exc)

        send_alert_email(
            subject=f"[RevOps CRASHED] Unexpected Error | {run_id}",
            body=(
                f"The FinTech RevOps Pipeline crashed with an unexpected error.\n\n"
                f"Run ID: {run_id}\n"
                f"Error: {exc}\n\n"
                f"Traceback (last 2000 chars):\n{tb_text[-2000:]}\n\n"
                f"Full Log File: {LOG_FILE}"
            ),
        )
        sys.exit(1)


if __name__ == "__main__":
    main()

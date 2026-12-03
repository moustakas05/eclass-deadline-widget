import truststore
truststore.inject_into_ssl()
import os
import certifi
os.environ["REQUESTS_CA_BUNDLE"] = certifi.where()
os.environ["SSL_CERT_FILE"] = certifi.where()
from pathlib import Path
import subprocess
import sys
import traceback

from dotenv import load_dotenv
import login_ui
import scraper
import widget

if getattr(sys, "frozen", False):
  BASE_DIR = Path(sys.executable).resolve().parent
else:
  BASE_DIR = Path(__file__).resolve().parent


def has_saved_credentials(university_id: str) -> bool:
  env_path = login_ui._credential_path(university_id)
  if not env_path.exists() and university_id == "uowm":
    # Backward compatibility with the original UOWM .env file.
    env_path = BASE_DIR / ".env"
  if not env_path.exists():
    return False
  load_dotenv(env_path, override=True, encoding="utf-8")
  return bool(os.getenv("ECLASS_USERNAME") and os.getenv("ECLASS_PASSWORD"))


def main() -> None:
  if "--widget-only" in sys.argv:
    widget.main()
    return

  try:
    university = login_ui.select_university()
  except Exception as exc:
    print(f"\n[ΣΦΑΛΜΑ ΚΑΤΑΛΟΓΟΥ]: {exc}")
    input("\nΠάτα ENTER για να κλείσει το παράθυρο...")
    return
  if not university:
    return

  university_id = university["id"]
  if university.get("auth_method") != "cas" or university.get("status") != "supported":
    print(
        f"\nΗ σύνδεση για το {university['name']} δεν υποστηρίζεται ακόμη. "
        "Επίλεξε UOWM μέχρι να προστεθεί και να δοκιμαστεί ο κατάλληλος "
        "μηχανισμός σύνδεσης."
    )
    input("\nΠάτα ENTER για να κλείσει το παράθυρο...")
    return

  username = None
  password = None
  if not has_saved_credentials(university_id):
    creds = login_ui.prompt_credentials(
        university_id=university_id,
        university_name=university["name"],
    )
    if not creds:
      return
    username, password = creds

  while True:
    try:
      scraper.main(username=username, password=password)
      break
    except SystemExit as exc:
      err_text = str(exc)
      if "login failed" in err_text.lower():
        credential_file = login_ui._credential_path(university_id)
        if credential_file.exists():
          credential_file.unlink()
        # If the legacy UOWM .env was used, remove it too; otherwise the
        # scraper would keep reloading the same rejected credentials.
        legacy_env = BASE_DIR / ".env"
        if university_id == "uowm" and legacy_env.exists():
          legacy_env.unlink()
        creds = login_ui.prompt_credentials(
            university_id=university_id,
            university_name=university["name"],
            error_msg="Λάθος στοιχεία σύνδεσης. Προσπαθήστε ξανά.",
        )
        if not creds:
          return
        username, password = creds
      else:
        print(f"\n[ΤΕΡΜΑΤΙΣΜΟΣ]: {err_text}")
        input("\nΠάτα ENTER για να κλείσει το παράθυρο...")
        return
    except Exception:
      print("\n[ΚΡΙΣΙΜΟ ΣΦΑΛΜΑ]:")
      traceback.print_exc()
      input("\nΠάτα ENTER για να κλείσει το παράθυρο...")
      return

  if getattr(sys, "frozen", False):
    cmd = [sys.executable, "--widget-only"]
  else:
    cmd = [sys.executable, __file__, "--widget-only"]

  creationflags = 0
  if sys.platform == "win32":
    creationflags = (
        subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
    )
  subprocess.Popen(cmd, creationflags=creationflags, close_fds=True)
  sys.exit(0)


if __name__ == "__main__":
  main()

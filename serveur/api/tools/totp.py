"""Affiche le code TOTP actuel d'un compte de démo (lit dev-secrets.json)."""
import json
import sys
import time

import pyotp

secrets = json.load(open("dev-secrets.json"))
email = sys.argv[1] if len(sys.argv) > 1 else "durand@vigie.test"
totp = pyotp.TOTP(secrets[email])
print(f"{totp.now()}  (encore {30 - int(time.time()) % 30} s)  {email}")
print(f"À ajouter dans une appli d'authentification : {totp.provisioning_uri(email, issuer_name='Vigie')}")

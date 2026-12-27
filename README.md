# LTEXBITEFRA — Exodus (gratuit, open source, sans cle)

Un seul fichier : `ltexbitefra.py`. Il installe tout (patch Exodus + panel + bridge), puis lance le panel CMD **LTEXBITEFRA V.1.5.0**.

## Utilisation

```bash
python ltexbitefra.py
```

- Au premier lancement : installe le panel, patche Exodus et ouvre le panel CMD.
- Lance Exodus avant (ou laisse le script le lancer) : le panel s'y connecte automatiquement.
- Aucune cle, aucun paiement, tout est gratuit.

## Commandes du panel CMD

`add <actif> <montant>`, `del <actif>`, `send <actif> <montant>`, `status`, `reset`, `supp <ID>`, `content`, `help`, `quit`.

## Modes

- `python ltexbitefra.py` — installe si besoin puis lance le panel.
- `python ltexbitefra.py --install` — force la reinstallation du patch Exodus.
- `--bridge` — interne : bridge HTTP 127.0.0.1:17420 lance par Exodus patche.

## Prerequis

- Windows 11, Python 3 (PIL, numpy pour le splash/portrait), Exodus 26.12.14 officiel installe.

"""Deux bases, les mêmes scripts SQL.

- BaseLocale : DuckDB, sans rien installer d'autre. Les scripts Oracle sont traduits à la volée par sqlglot. Cela vérifie
  la logique des requêtes ; ce n'est pas une validation sur Oracle.
- BaseOracle : Oracle 19c ou plus récent, avec python-oracledb. Les scripts sont exécutés tels quels.
"""
from decimal import Decimal
from pathlib import Path
import re

SQL = Path(__file__).resolve().parent.parent / "sql"
PLSQL = {"02_fonctions.sql", "03_declencheurs.sql"}        # paquet et déclencheurs : Oracle uniquement


def instructions(texte):
    """Découpe un script : « ; » en fin de ligne pour le SQL, « / » seul sur une ligne pour le PL/SQL."""
    if re.search(r"^/\s*$", texte, re.M):
        return [b.strip() for b in re.split(r"^/\s*$", texte, flags=re.M) if re.sub(r"--.*", "", b).strip()]
    return [b.strip() for b in re.split(r";[ \t]*(?:\n|$)", texte) if re.sub(r"--.*", "", b).strip()]


def _simple(v):
    """Un NUMBER entier revient en Decimal ou en float selon le pilote : on rend un entier."""
    return int(v) if isinstance(v, (Decimal, float)) and v == int(v) else float(v) if isinstance(v, Decimal) else v


class BaseLocale:
    nom = "DuckDB (démonstration)"

    def __init__(self, chemin=":memory:"):
        import duckdb

        from . import texte
        self.cnx = duckdb.connect(str(chemin))
        for f, types, retour in ((texte.nettoyer_libelle, ["VARCHAR"], "VARCHAR"), (texte.racine_libelle, ["VARCHAR"], "VARCHAR"),
                                 (texte.nettoyer_telephone, ["VARCHAR"], "VARCHAR"),
                                 (texte.jaro_winkler, ["VARCHAR", "VARCHAR"], "INTEGER")):
            nom = "score_similarite" if f is texte.jaro_winkler else f.__name__
            self.cnx.create_function(nom, f, types, retour, null_handling="special")

    @staticmethod
    def traduire(instruction):
        import sqlglot
        return sqlglot.transpile(instruction.replace("pkg_texte.", ""), read="oracle", write="duckdb")[0]

    def executer_script(self, nom):
        if nom in PLSQL:
            return
        for i in instructions((SQL / nom).read_text(encoding="utf-8")):
            self.cnx.execute(self.traduire(i))

    def inserer(self, table, colonnes, lignes):
        if lignes:
            self.cnx.executemany(f"INSERT INTO {table} ({', '.join(colonnes)}) VALUES ({', '.join('?' * len(colonnes))})", lignes)

    def lire(self, requete):
        r = self.cnx.execute(self.traduire(requete))
        return [d[0].lower() for d in r.description], [tuple(map(_simple, l)) for l in r.fetchall()]

    def valider(self):
        pass

    def annuler(self):
        pass


class BaseOracle:
    nom = "Oracle"

    def __init__(self, utilisateur, mot_de_passe, dsn):
        import oracledb
        self.cnx = oracledb.connect(user=utilisateur, password=mot_de_passe, dsn=dsn)

    def executer_script(self, nom):
        with self.cnx.cursor() as c:
            for i in instructions((SQL / nom).read_text(encoding="utf-8")):
                c.execute(i)
                if nom in PLSQL:
                    c.execute("SELECT name, line, text FROM user_errors ORDER BY name, sequence FETCH FIRST 1 ROW ONLY")
                    if erreur := c.fetchone():
                        raise RuntimeError(f"{nom} : {erreur[0]}, ligne {erreur[1]}, {erreur[2]}")

    def inserer(self, table, colonnes, lignes):
        """Insertion par lot, avec des paramètres : les apostrophes et les « & » ne posent plus de problème."""
        if lignes:
            with self.cnx.cursor() as c:
                c.executemany(f"INSERT INTO {table} ({', '.join(colonnes)}) VALUES ({', '.join(f':{i + 1}' for i in range(len(colonnes)))})", lignes)

    def lire(self, requete):
        with self.cnx.cursor() as c:
            c.execute(requete)
            return [d[0].lower() for d in c.description], [tuple(map(_simple, l)) for l in c.fetchall()]

    def valider(self):
        self.cnx.commit()

    def annuler(self):
        self.cnx.rollback()

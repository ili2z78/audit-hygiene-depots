"""Les quatre contrôles. Chaque fonction renvoie True si le défaut est présent.

Responsable : Tom
"""


def no_ci(workflow_files):
    """Aucun fichier .yml dans .github/workflows/."""
    for name in workflow_files:
        if name.lower().endswith(".yml") or name.lower().endswith(".yaml"):
            return False
    return True


def no_readme(root_files):
    """Aucun fichier README* à la racine."""
    for name in root_files:
        if name.upper().startswith("README"):
            return False
    return True


def no_license(root_files):
    """Aucun fichier LICENSE* ou COPYING* à la racine."""
    for name in root_files:
        if name.upper().startswith("COPYING") or name.upper().startswith("LICENSE"):
            return False
    return True



def unprotected_default(protected):
    """La branche par défaut n'est pas protégée."""
    raise NotImplementedError


def findings_for(root_files, workflow_files, protected):
    """Renvoie la liste des identifiants trouvés, ex. ["no_license", "unprotected_default"]."""
    raise NotImplementedError

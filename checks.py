"""Les quatre contrôles. Chaque fonction renvoie True si le défaut est présent.

Responsable : Tom
"""


def no_ci(workflow_files):
    """Aucun fichier .yml dans .github/workflows/."""
    raise NotImplementedError


def no_readme(root_files):
    for name in root_files:
        if name.upper().startswith("README"):
            return False
    return True        
        

def no_license(root_files):
    """Aucun fichier LICENSE* ou COPYING* à la racine."""
    raise NotImplementedError


def unprotected_default(protected):
    """La branche par défaut n'est pas protégée."""
    raise NotImplementedError


def findings_for(root_files, workflow_files, protected):
    """Renvoie la liste des identifiants trouvés, ex. ["no_license", "unprotected_default"]."""
    raise NotImplementedError

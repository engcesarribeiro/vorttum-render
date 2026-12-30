from django.contrib.staticfiles.finders import FileSystemFinder

# Fora do /static/: a exportação da prévia e o código das telas da equipe (servido em /equipe/js/ só
# para a equipe, achado B13 da auditoria; a lista é a mesma de urls.EQUIPE_JS).
FORA = ("previa-bb.json", "edicoes.js", "gestao.js", "mapa.js", "admin.js")


class ArquivosAluno(FileSystemFinder):
    """Arquivos de dist/ que o site serve em /static/ para qualquer um."""

    def find(self, path, *args, **kwargs):
        if path.replace("\\", "/").split("/")[-1] in FORA:
            return []
        return super().find(path, *args, **kwargs)

    def list(self, ignore_patterns):
        yield from super().list([*ignore_patterns, *FORA])

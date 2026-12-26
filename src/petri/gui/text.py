"""Interface text: English, then Brazilian Portuguese."""

from PySide6.QtCore import QLocale

from petri.errors import PetriError

OUTLINE = "O contorno não é uma elipse válida dentro da imagem."

TEXT = {
    # First screen
    "intro": (
        "Count colonies in photographs of Petri dishes. Everything stays on this computer.",
        "Conte colônias em fotografias de placas de Petri. Tudo fica neste computador.",
    ),
    "open": ("Open photograph…", "Abrir fotografia…"),
    "drop": (
        "Or drop a JPEG or PNG file anywhere in this window.",
        "Ou solte um arquivo JPEG ou PNG em qualquer lugar desta janela.",
    ),
    "recent": ("Continue where you left off", "Continue de onde parou"),
    "not_started": ("Not started", "Não iniciada"),
    "missing": ("Photograph missing", "Fotografia ausente"),
    "colonies_one": ("1 colony", "1 colônia"),
    "colonies_many": ("{count} colonies", "{count} colônias"),
    "file_filter": ("Photographs", "Fotografias"),
    # Toolbar
    "photographs": ("‹ Photographs", "‹ Fotografias"),
    "photographs_hint": (
        "Open another photograph. This one is already saved.",
        "Abrir outra fotografia. Esta já está salva.",
    ),
    "undo": ("Undo", "Desfazer"),
    "undo_hint": ("Undo (Ctrl+Z)", "Desfazer (Ctrl+Z)"),
    "redo": ("Redo", "Refazer"),
    "redo_hint": ("Redo (Ctrl+Y)", "Refazer (Ctrl+Y)"),
    "zoom_out": ("Zoom out (Ctrl+−)", "Diminuir zoom (Ctrl+−)"),
    "zoom_in": ("Zoom in (Ctrl++)", "Aumentar zoom (Ctrl++)"),
    "fit": ("Fit", "Ajustar"),
    "fit_hint": (
        "Fit the photograph to the window (Ctrl+0)",
        "Ajustar a fotografia à janela (Ctrl+0)",
    ),
    # Fitting the outline
    "outline_title": ("Fit the dish", "Ajuste o contorno à placa"),
    "outline_help": (
        "<p>Drag the yellow outline over the dish and resize it with the handles.</p>"
        "<p>Side handles stretch it into an ellipse; the round handle at the top rotates it.</p>"
        "<p>Only colonies inside the outline can be marked.</p>",
        "<p>Arraste o contorno amarelo até a placa e redimensione-o pelas alças.</p>"
        "<p>As alças laterais o esticam em uma elipse; a alça redonda no topo o gira.</p>"
        "<p>Só é possível marcar colônias dentro do contorno.</p>",
    ),
    "outline_reset": ("Reset to circle", "Voltar ao círculo"),
    "count": ("Count colonies", "Contar colônias"),
    "keep_counting": ("Keep counting", "Continuar contando"),
    "discard_title_one": ("Discard 1 marker?", "Descartar 1 marcador?"),
    "discard_title_many": (
        "Discard {count} markers?",
        "Descartar {count} marcadores?",
    ),
    "discard_body": (
        "A different outline starts a new, empty count. The markers already on this "
        "photograph will be lost, and this cannot be undone.",
        "Um contorno diferente inicia uma contagem nova e vazia. Os marcadores que já "
        "estão nesta fotografia serão perdidos, e isso não pode ser desfeito.",
    ),
    "discard": ("Discard markers", "Descartar marcadores"),
    "keep": ("Keep markers", "Manter marcadores"),
    # Counting
    "current_count": ("Current count", "Contagem atual"),
    "autosave": (
        "Everything is saved automatically.",
        "Tudo é salvo automaticamente.",
    ),
    "count_help": (
        "<p><b>Click</b> a colony to mark it.</p>"
        "<p><b>Drag</b> a marker to move it.</p>"
        "<p><b>Right-click</b> a marker to remove it, or select it and press "
        "<b>Delete</b>.</p>"
        "<p><b>Scroll</b> to zoom. <b>Drag</b> the photograph to move around.</p>"
        "<p>Hold <b>H</b> to hide the markers.</p>",
        "<p><b>Clique</b> em uma colônia para marcar.</p>"
        "<p><b>Arraste</b> um marcador para mover.</p>"
        "<p><b>Clique com o botão direito</b> em um marcador para remover, ou "
        "selecione e pressione <b>Delete</b>.</p>"
        "<p><b>Role</b> para dar zoom. <b>Arraste</b> a fotografia para navegar.</p>"
        "<p>Segure <b>H</b> para ocultar os marcadores.</p>",
    ),
    "change_outline": ("Change outline", "Alterar contorno"),
    "export": ("Save annotated image…", "Salvar imagem anotada…"),
    "export_name": ("{name} count", "{name} contagem"),
    # Notices
    "outside": (
        "That point is outside the outline.",
        "Esse ponto está fora do contorno.",
    ),
    "outside_returned": (
        "That point is outside the outline. The marker went back to where it was.",
        "Esse ponto está fora do contorno. O marcador voltou para onde estava.",
    ),
    "reopened": (
        "You opened this photograph before. Here is your saved work.",
        "Você já abriu esta fotografia. Aqui está o trabalho salvo.",
    ),
    "exported": ("Image saved: {name}", "Imagem salva: {name}"),
    # Problems
    "open_failed": (
        "The photograph could not be opened",
        "Não foi possível abrir a fotografia",
    ),
    "save_failed": ("The change was not saved", "A alteração não foi salva"),
    "save_failed_body": (
        "{problem}\n\nThe window shows the last saved version.",
        "{problem}\n\nA janela mostra a última versão salva.",
    ),
    "export_failed": ("Nothing was exported", "Nada foi exportado"),
    "start_failed": ("petri could not start", "Não foi possível iniciar o petri"),
    "already_open": ("petri is already open.", "O petri já está aberto."),
    "technical": ("Technical detail: {detail}", "Detalhe técnico: {detail}"),
}

# English comes with the error. A code that is missing here is shown in English.
PORTUGUESE_ERRORS = {
    "newer_workspace": "Esta pasta de dados foi salva por uma versão mais nova do petri. Atualize o petri para abri-la.",
    "unsupported_image": "Este não é um arquivo JPEG ou PNG legível.",
    "image_too_large": "Esta imagem tem pixels demais para ser aberta.",
    "corrupt_image": "Os dados da imagem estão danificados ou incompletos.",
    "file_too_large": "O arquivo é maior que 200 MB.",
    "image_changed": "A fotografia original foi modificada.",
    "image_missing": "A fotografia original não está na pasta de dados.",
    "roi_outside_image": OUTLINE,
    "roi_degenerate": OUTLINE,
    "roi_non_finite": OUTLINE,
    "invalid_edit": "A alteração não corresponde ao que está salvo.",
    "not_found": "Este item não existe mais.",
    "stale_sequence": "Esta contagem foi alterada em outro lugar depois de ser aberta.",
    "wrong_status": "Isso não é possível na situação atual da contagem.",
}


def system_is_portuguese() -> bool:
    # The language of the interface, which on Windows can differ from the regional format.
    languages = QLocale.system().uiLanguages()
    return bool(languages) and languages[0].lower().split("-")[0] == "pt"


class Texts:
    def __init__(self, portuguese: bool) -> None:
        self.portuguese = portuguese

    def __call__(self, key: str, **values: object) -> str:
        return TEXT[key][self.portuguese].format(**values)

    def counted(self, key: str, count: int) -> str:
        return self(f"{key}_one" if count == 1 else f"{key}_many", count=count)

    def problem(self, error: Exception) -> str:
        if not isinstance(error, PetriError):
            return self("technical", detail=error)
        if self.portuguese:
            return PORTUGUESE_ERRORS.get(error.code, error.message)
        return error.message

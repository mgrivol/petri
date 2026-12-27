"""Interface text: English, then Brazilian Portuguese."""

from collections.abc import Callable

from PySide6.QtCore import QLocale

from petri.errors import PetriError

OUTLINE = "O contorno não é uma elipse válida dentro da imagem."

# In the order of the texts below. These initials are the same in both languages.
LANGUAGES = ("EN", "BR")

TEXT = {
    # Steps, always visible
    "step_outline": ("Fit the dish", "Ajustar o contorno"),
    "step_outline_hint": (
        "Go to the outline of the dish. The markers stay unless you change it.",
        "Ir para o contorno da placa. Os marcadores permanecem se você não o alterar.",
    ),
    "step_plate": ("Describe the plate", "Descrever a placa"),
    "step_plate_hint": (
        "Optional: help the automatic count with what you know about this plate.",
        "Opcional: ajude a contagem automática com o que você sabe sobre esta placa.",
    ),
    "step_count": ("Count colonies", "Contar colônias"),
    "step_count_hint": (
        "Go to the markers. First fit the dish and choose how to count.",
        "Ir para os marcadores. Primeiro ajuste o contorno e escolha como contar.",
    ),
    "step_checked": ("✓ You checked this step.", "✓ Você já conferiu este passo."),
    "step_not_checked": ("Not checked yet.", "Ainda não conferido."),
    "checked": ("I checked this step", "Já conferi este passo"),
    "checked_hint": (
        "Shown as a tick in the steps at the top. A change you make ticks it for you.",
        "Aparece como um sinal de conferido nos passos do topo. Uma alteração sua já o "
        "marca.",
    ),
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
    "recent_empty": (
        "The photographs you open appear here.",
        "As fotografias que você abrir aparecem aqui.",
    ),
    "waiting": ("Not started yet", "Ainda não iniciadas"),
    "waiting_empty": (
        "The photographs you reset appear here.",
        "As fotografias que você redefinir aparecem aqui.",
    ),
    "not_counted": ("Not counted yet", "Ainda sem contagem"),
    "more_hint": ("Reset or remove", "Redefinir ou remover"),
    "more_waiting_hint": ("Remove", "Remover"),
    "reset_plate": ("Reset photograph", "Redefinir fotografia"),
    "remove_plate": ("Remove from petri", "Remover do petri"),
    "reset_title": ("Erase all work on {name}?", "Apagar todo o trabalho em {name}?"),
    "reset_body": (
        "The outline, the description of the plate and all markers will be lost, and "
        "this cannot be undone. The photograph itself moves to “Not started yet”.",
        "O contorno, a descrição da placa e todos os marcadores serão perdidos, e isso "
        "não pode ser desfeito. A fotografia em si vai para “Ainda não iniciadas”.",
    ),
    "remove_title": ("Remove {name} from petri?", "Remover {name} do petri?"),
    "remove_body": (
        "petri deletes its own copy of the photograph and all work saved on it, and "
        "this cannot be undone. The file it was opened from is not touched.",
        "O petri apaga a própria cópia da fotografia e todo o trabalho salvo nela, e "
        "isso não pode ser desfeito. O arquivo de onde ela foi aberta não é alterado.",
    ),
    "remove": ("Remove", "Remover"),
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
    "zoom_out_hint": ("Zoom out (Ctrl+−)", "Diminuir zoom (Ctrl+−)"),
    "zoom_in_hint": ("Zoom in (Ctrl++)", "Aumentar zoom (Ctrl++)"),
    "fit": ("Fit", "Ajustar"),
    "fit_hint": (
        "Fit the photograph to the window (Ctrl+0)",
        "Ajustar a fotografia à janela (Ctrl+0)",
    ),
    # Fitting the outline
    "outline_title": ("Fit the dish", "Ajuste o contorno à placa"),
    "outline_help": (
        "<p>The yellow outline must follow the outer edge of the dish. Drag it into "
        "place and resize it with the handles.</p>"
        "<p>Side handles stretch it into an ellipse; the round handle at the top rotates it.</p>"
        "<p>Only colonies inside the outline can be marked.</p>",
        "<p>O contorno amarelo deve seguir a borda externa da placa. Arraste-o até o "
        "lugar e redimensione-o pelas alças.</p>"
        "<p>As alças laterais o esticam em uma elipse; a alça redonda no topo o gira.</p>"
        "<p>Só é possível marcar colônias dentro do contorno.</p>",
    ),
    "outline_refit": ("Fit automatically", "Ajustar automaticamente"),
    "outline_reset": ("Reset to circle", "Voltar ao círculo"),
    "dish_not_found": (
        "The dish was not found. Fit the outline by hand.",
        "A placa não foi encontrada. Ajuste o contorno manualmente.",
    ),
    # Describing the plate
    "plate_title": ("Describe the plate", "Descreva a placa"),
    "plate_help": (
        "Optional. Used the next time you count automatically.",
        "Opcional. Usado na próxima vez que você contar automaticamente.",
    ),
    "usable": ("Usable agar", "Ágar útil"),
    "usable_help": (
        "Only what is inside the dashed line is counted automatically.",
        "Só o que está dentro da linha tracejada é contado automaticamente.",
    ),
    "colors": ("Colors", "Cores"),
    "spot_agar": ("Bare agar", "Ágar livre"),
    "spot_colony": ("Colonies", "Colônias"),
    "spot_agar_help": (
        "Click a few spots of bare agar on the photograph, above all between crowded "
        "colonies. Right-click a spot to remove it.",
        "Clique em alguns pontos de ágar livre na fotografia, principalmente entre "
        "colônias muito próximas. Clique com o botão direito em um ponto para removê-lo.",
    ),
    "spot_colony_help": (
        "Click one or more colonies of each color. Anything of another color is then "
        "ignored. Right-click a spot to remove it.",
        "Clique em uma ou mais colônias de cada cor. O que tiver outra cor será "
        "ignorado. Clique com o botão direito em um ponto para removê-lo.",
    ),
    "sizes": ("Colony size", "Tamanho das colônias"),
    "smallest": ("Smallest", "Menor"),
    "largest": ("Largest", "Maior"),
    "sizes_help": (
        "Point at a colony to compare it with the two white circles. The millimeters "
        "are for a dish 90 mm wide.",
        "Aponte para uma colônia para compará-la com os dois círculos brancos. Os "
        "milímetros valem para uma placa de 90 mm.",
    ),
    "plate_reset": ("Reset sliders", "Restaurar controles"),
    "count_automatically": ("Count automatically", "Contar automaticamente"),
    "count": ("Count by hand", "Contar manualmente"),
    "keep_counting": ("Keep counting", "Continuar contando"),
    "discard_title_none": (
        "Discard your corrections?",
        "Descartar suas correções?",
    ),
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
    "discard_automatic_body": (
        "An automatic count starts from the beginning. The markers and corrections "
        "on this photograph will be lost, and this cannot be undone.",
        "Uma contagem automática começa do zero. Os marcadores e as correções desta "
        "fotografia serão perdidos, e isso não pode ser desfeito.",
    ),
    "discard": ("Discard", "Descartar"),
    "keep": ("Keep", "Manter"),
    # Counting
    "current_count": ("Current count", "Contagem atual"),
    "autosave": (
        "Everything is saved automatically.",
        "Tudo é salvo automaticamente.",
    ),
    "automatic_note": (
        "<p><b>Counted automatically. Check it.</b> Small or crowded colonies may be "
        "missing. On an overgrown plate the number means nothing.</p>"
        "<p>If many are wrong, describe the plate in step 2 and count again.</p>",
        "<p><b>Contagem automática. Confira.</b> Colônias pequenas ou muito próximas "
        "podem faltar. Em uma placa tomada por colônias, o número não significa nada.</p>"
        "<p>Se muitas estiverem erradas, descreva a placa no passo 2 e conte de novo.</p>",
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
    "export": ("Save annotated image…", "Salvar imagem anotada…"),
    "export_name": ("{name} count", "{name} contagem"),
    "export_mask": ("Save colony mask…", "Salvar máscara das colônias…"),
    "mask_hint": (
        "A black and white image of the colonies with a blue edge. Colonies marked by "
        "hand are not in it.",
        "Uma imagem em preto e branco das colônias com borda azul. As colônias marcadas "
        "manualmente não aparecem nela.",
    ),
    "mask_name": ("{name} mask", "{name} máscara"),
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
    "list_failed": (
        "The photograph could not be reset or removed",
        "Não foi possível redefinir ou remover a fotografia",
    ),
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
        self._shown: list[tuple[Callable[[str], object], str]] = []

    def show(self, put: Callable[[str], object], key: str) -> None:
        """Give a widget its text, now and whenever the language changes."""
        self._shown.append((put, key))
        put(self(key))

    def change_language(self, portuguese: bool) -> None:
        self.portuguese = portuguese
        for put, key in self._shown:
            put(self(key))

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

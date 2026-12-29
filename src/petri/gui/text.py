"""Interface text: English, then Brazilian Portuguese."""

from collections.abc import Callable

from PySide6.QtCore import QLocale

from petri.errors import PetriError

OUTLINE = "O contorno não é uma elipse válida dentro da imagem."

# In the order of the texts below. These initials are the same in both languages.
LANGUAGES = ("EN", "BR")

TEXT = {
    # First screen
    "intro": (
        "Count colonies in photographs of Petri dishes. Everything stays on this computer.",
        "Conte colônias em fotografias de placas de Petri. Tudo fica neste computador.",
    ),
    "open": ("Open photograph…", "Abrir fotografia…"),
    "open_help": (
        "You can also drop a JPEG or PNG file anywhere in this window.",
        "Você também pode soltar um arquivo JPEG ou PNG em qualquer lugar desta janela.",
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
    "erase": ("Erase", "Apagar"),
    "keep": ("Keep", "Manter"),
    "reset_title": ("Erase all work on {name}?", "Apagar todo o trabalho em {name}?"),
    "reset_body": (
        "The outline, the description of the plate and all markers will be lost, and "
        "this cannot be undone. The photograph itself is kept, under “Not started yet”.",
        "O contorno, a descrição da placa e todos os marcadores serão perdidos, e isso "
        "não pode ser desfeito. A fotografia em si é mantida, em “Ainda não iniciadas”.",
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
    "reset": ("Reset", "Redefinir"),
    "reset_hint": (
        "Erase all work on this photograph and start again",
        "Apagar todo o trabalho nesta fotografia e recomeçar",
    ),
    "zoom_out_hint": ("Zoom out (Ctrl+−)", "Diminuir zoom (Ctrl+−)"),
    "zoom_in_hint": ("Zoom in (Ctrl++)", "Aumentar zoom (Ctrl++)"),
    "rename_hint": ("Click to rename", "Clique para renomear"),
    "rename_body": (
        "Name in petri. The file it was opened from keeps its own.",
        "Nome no petri. O arquivo de onde ela foi aberta mantém o seu.",
    ),
    "fit": ("Fit", "Ajustar"),
    "fit_hint": (
        "Fit the photograph to the window (Ctrl+0)",
        "Ajustar a fotografia à janela (Ctrl+0)",
    ),
    # The count
    "count_title": ("Count", "Contagem"),
    "not_counted_note": ("Not counted yet.", "Ainda sem contagem."),
    "not_counted_help": (
        "Click a colony to count by hand, or let petri start.",
        "Clique em uma colônia para contar manualmente ou deixe o petri começar.",
    ),
    "automatic_note": (
        "Counted automatically: check it.",
        "Contagem automática: confira.",
    ),
    "automatic_help": (
        "Small or crowded colonies may be missing, and on an overgrown plate the number "
        "means nothing.",
        "Colônias pequenas ou muito próximas podem faltar, e em uma placa tomada por "
        "colônias o número não significa nada.",
    ),
    "manual_note": ("Counted by hand.", "Contagem manual."),
    "count_automatically": ("Count automatically", "Contar automaticamente"),
    "count": ("Count by hand", "Contar manualmente"),
    "clear": ("Clear count", "Limpar contagem"),
    "clear_hint": (
        "Remove every marker and correction, to start again. Undo brings them back.",
        "Remover todos os marcadores e correções, para recomeçar. Desfazer os traz de "
        "volta.",
    ),
    # What a click does
    "click_marks": ("A click marks", "Um clique marca"),
    "tool_marker": ("Colony", "Colônia"),
    "tool_marker_hint": (
        "Count the colonies you click (1)",
        "Contar as colônias em que você clicar (1)",
    ),
    "tool_marker_help": (
        "<b>Drag</b> a marker to move it. <b>Right-click</b> it to remove it. "
        "<b>Scroll</b> to zoom, <b>drag</b> to move around, hold <b>H</b> to hide the "
        "marks.",
        "<b>Arraste</b> um marcador para mover. <b>Clique com o botão direito</b> para "
        "remover. <b>Role</b> para dar zoom, <b>arraste</b> para navegar, segure "
        "<b>H</b> para ocultar as marcas.",
    ),
    "tool_agar": ("Agar", "Ágar"),
    "tool_agar_hint": (
        "Show petri what bare agar looks like (2)",
        "Mostrar ao petri como é o ágar livre (2)",
    ),
    "tool_agar_help": (
        "Click a few spots of <b>bare agar</b>, above all between crowded colonies. "
        "They help the automatic count and are not counted. <b>Right-click</b> a spot "
        "to remove it.",
        "Clique em alguns pontos de <b>ágar livre</b>, principalmente entre colônias "
        "muito próximas. Eles ajudam a contagem automática e não são contados. "
        "<b>Clique com o botão direito</b> em um ponto para removê-lo.",
    ),
    "tool_colony": ("Color", "Cor"),
    "tool_colony_hint": (
        "Show petri the color of the colonies (3)",
        "Mostrar ao petri a cor das colônias (3)",
    ),
    "tool_colony_help": (
        "Click a colony of <b>each color</b>. The automatic count then ignores other "
        "colors. These spots are not counted. <b>Right-click</b> a spot to remove it.",
        "Clique em uma colônia de <b>cada cor</b>. A contagem automática ignora então as "
        "outras cores. Estes pontos não são contados. <b>Clique com o botão direito</b> "
        "em um ponto para removê-lo.",
    ),
    # The dish
    "outline_title": ("Dish", "Placa"),
    "outline_help": (
        "The yellow line must follow the outer edge of the dish. Drag the line to move "
        "it, or its handles to reshape it.",
        "A linha amarela deve seguir a borda externa da placa. Arraste a linha para "
        "movê-la, ou as alças para mudar a forma.",
    ),
    "outline_refit": ("Find it again", "Achar de novo"),
    "outline_reset": ("Make a circle", "Tornar círculo"),
    "dish_not_found": (
        "The dish was not found. Fit the yellow outline by hand.",
        "A placa não foi encontrada. Ajuste o contorno amarelo manualmente.",
    ),
    "left_out_one": (
        "1 marker you placed is now outside the outline, and was removed.",
        "1 marcador seu ficou fora do contorno e foi removido.",
    ),
    "left_out_many": (
        "{count} markers you placed are now outside the outline, and were removed.",
        "{count} marcadores seus ficaram fora do contorno e foram removidos.",
    ),
    # The plate
    "plate_title": ("Colonies to find", "Colônias a encontrar"),
    "plate_help": (
        "Optional. An automatic count follows every change, and keeps your corrections.",
        "Opcional. A contagem automática segue cada alteração e mantém suas correções.",
    ),
    "usable": ("Usable agar (dashed line)", "Ágar útil (linha tracejada)"),
    "smallest": ("Smallest colony", "Menor colônia"),
    "largest": ("Largest colony", "Maior colônia"),
    "sizes_at_pointer": (
        "Show both sizes at the pointer",
        "Mostrar tamanhos no cursor",
    ),
    "sizes_at_pointer_hint": (
        "Two white circles to hold against the colonies. The millimeters are for a dish "
        "90 mm wide.",
        "Dois círculos brancos para comparar com as colônias. Os milímetros valem para "
        "uma placa de 90 mm.",
    ),
    "plate_reset": ("Reset sliders", "Restaurar controles"),
    # The view
    "opacity": ("Marks", "Marcas"),
    "opacity_hint": (
        "Fade the outline, markers and spots. At 0% they are hidden, and nothing can "
        "be edited.",
        "Esmaecer o contorno, os marcadores e os pontos. Em 0% ficam ocultos, e nada "
        "pode ser editado.",
    ),
    # Files
    "export": ("Save…", "Salvar…"),
    "export_name": ("{name} count", "{name} contagem"),
    "masks": ("Masks", "Máscaras"),
    "mask_hint": (
        "Black and white images of the dish, the usable agar, or the colonies with a "
        "blue edge. Only an automatic count has them. Colonies marked by hand are not "
        "in their mask.",
        "Imagens em preto e branco da placa, do ágar útil ou das colônias com borda "
        "azul. Só uma contagem automática as tem. As colônias marcadas manualmente não "
        "aparecem na máscara delas.",
    ),
    "mask_name": ("{name} mask", "{name} máscara"),
    "save_in": ("Save in", "Salvar em"),
    "choose_folder": ("Choose a folder", "Escolher uma pasta"),
    "check_image": ("Image with the count", "Imagem com a contagem"),
    "check_dish": ("Dish", "Placa"),
    "check_agar": ("Usable agar", "Ágar útil"),
    "check_colonies": ("Colonies", "Colônias"),
    "save": ("Save", "Salvar"),
    "cancel": ("Cancel", "Cancelar"),
    # The end of each file name.
    "mask_dish": ("dish", "placa"),
    "mask_agar": ("agar", "ágar"),
    "mask_colonies": ("colonies", "colônias"),
    "will_replace": (
        "Save will replace these files:\n{names}",
        "Salvar vai substituir estes arquivos:\n{names}",
    ),
    "replace_title": ("Replace earlier files?", "Substituir arquivos anteriores?"),
    "replace_body": (
        "These files already exist:\n{names}",
        "Estes arquivos já existem:\n{names}",
    ),
    "replace": ("Replace", "Substituir"),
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
    "exported": ("Saved: {name}", "Salvo: {name}"),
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
    "export_failed": ("Not everything was saved", "Nem tudo foi salvo"),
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

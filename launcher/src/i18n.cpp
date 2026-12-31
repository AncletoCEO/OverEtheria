#include "i18n.hpp"

#include <array>
#include <cctype>
#include <cstdlib>
#include <string>

#ifdef _WIN32
#include <windows.h>
#endif

namespace oe::i18n {
namespace {

using Catalog = std::array<const char *, static_cast<std::size_t>(Key::Count)>;

// English is the source of truth: every key must have a non-empty entry here.
constexpr Catalog kEn = {
    /* StatusReady */ "ready to play",
    /* StatusNotReady */ "preparation pending",
    /* LanguageLabel */ "Language:",

    /* TabGame */ "Game",
    /* TabVideo */ "Video",
    /* TabControls */ "Controls",
    /* TabSave */ "Saves",

    /* GameIntro */ "Choose your copy of Sword of Etheria. We check the disc and prepare the game on your "
                     "machine: the ISO is never uploaded anywhere and, once it finishes, you no longer need it.",
    /* ChooseIso */ "Choose ISO...",
    /* Check */ "Check",
    /* NoFileChosen */ "no file chosen",
    /* ChooseIsoHint */ "Choose the file and press «Check».",
    /* GameFolderLabel */ "Game engine folder",
    /* GameReady */ "The game is prepared.",
    /* GameNotReady */ "The game still needs preparing.",
    /* RuntimeUpdateAvailable */ "A runtime update is available (performance & bug fixes). Click «Update runtime» to rebuild without re-extracting the ISO.",
    /* UpdateRuntime */ "Update runtime",
    /* PrepareGame */ "Prepare game",
    /* PrepareStarting */ "Preparing the game: it may take several minutes.",
    /* PrepareStartFailed */ "Could not start the preparation (check the log).",
    /* PrepareProgressFallback */ "preparing the game",
    /* OpenLog */ "Open log",
    /* PrepareLogHeader */ "Preparation log",
    /* NoLogs */ "No log entries yet.",
    /* GameContentLabel */ "Game content (the extracted ISO)",
    /* ContentExtractedFmt */ "Extracted: %zu files, %.1f GB (the ISO is no longer needed).",
    /* ContentNotExtracted */ "Not extracted: «Prepare game» copies the ISO content once.",
    /* OpenContentFolder */ "Open content folder",
    /* PrepareDone */ "Done: the game is prepared.",
    /* PrepareDoneNoExe */ "The preparation finished but the game executable is missing. Check the log.",
    /* PrepareFailedFmt */ "The preparation did not finish (code %s). Check the log to see what happened.",

    /* InternalResolution */ "Internal resolution",
    /* ResolutionHint */ "1x is the console resolution; 2x-3x look sharper and need more GPU; 4x-6x need a strong GPU.",
    /* Fullscreen */ "Fullscreen",
    /* Widescreen */ "Widescreen (16:9)",
    /* WidescreenHint */ "Hor+ widens the view instead of stretching it; the 2D HUD stays in 4:3 by default.",
    /* HudMode */ "HUD layer",
    /* Hud43 */ "4:3 safe (centred)",
    /* HudWide */ "Full width",
    /* HudHint */ "Only with widescreen: keep the 2D HUD, texts and videos in a centred 4:3 area or extend them to the edges.",
    /* VideoFormat */ "Video format",
    /* VideoFormatHint */ "The game also asks this the first time; this option takes precedence.",
    /* PresentationFilter */ "Presentation filter",
    /* FilterInteger */ "Integer (crisp)",
    /* FilterBilinear */ "Bilinear (soft)",
    /* FilterCas */ "CAS (sharp)",
    /* FilterHint */ "Filters the picture shown in the window; the internal frame does not change.",
    /* UpscaleFmvHud */ "Upscale FMV & HUD",
    /* UpscaleFmvHudHint */ "Runtime upscale of the 2D sampling of FMV video, HUD, dialogues and menus; 3D keeps the internal resolution. Off keeps the original look; it needs a resolution above 1x and costs GPU on full-screen video.",
    /* FmvQualityMode */ "FMV quality mode",
    /* FmvModeNone */ "None (original)",
    /* FmvModeRealtime */ "Realtime (deblock + FSR)",
    /* FmvModeHd */ "HD pack (opt-in)",
    /* FmvModeHint */ "None matches the original runtime output. Realtime applies lightweight MPEG-2 deblocking + edge-adaptive scaling once per frame (and decouples heavy 2D resampling at 4x-6x). HD pack looks for pre-upscaled videos in your data folder and falls back to Realtime when missing.",
    /* FmvHdPackStatusFmt */ "HD pack: %d / 61 videos ready in %s",
    /* FmvHdPackMissing */ "Optional HD pack not generated yet (~1.2-3 GB, ~25-40 min, resumable). Until it exists, HD mode automatically falls back to Realtime.",
    /* FmvHdToolsFmt */ "Tool detected: ffmpeg = %s",
    /* FmvHdNeedFfmpeg */ "Install ffmpeg first to generate HD videos (Linux: sudo apt install ffmpeg). Without it, use Realtime mode.",
    /* FmvHdNeedAssets */ "Prepare the game from your ISO in the Game tab first so the movie files are extracted.",
    /* FmvHdGenerate */ "Generate HD pack",
    /* FmvHdCancel */ "Cancel",
    /* FmvHdGenerating */ "Generating HD videos (you can cancel anytime and resume later)...",
    /* FmvHdDone */ "HD pack generation finished.",
    /* FmvHdFailedFmt */ "HD pack failed (exit %d). Check the log for details.",
    /* FmvHdOpenFolder */ "Open HD folder",
    /* FmvHdOpenLog */ "Open HD log",
    /* HdTextures */ "HD 2D textures (titlecards)",
    /* HdTexturesHint */ "Opt-in replacement of clean 2D asset textures (title-card illustrations) with PNGs from your local hd-textures folder; the animated title letters stay untouched and it is off by default.",
    /* HdTexturesStatusFmt */ "HD textures: %d PNG(s) in %s",
    /* HdTexturesMissing */ "Optional HD titlecards not generated yet. Click «Generate HD titlecards» below to extract and upscale all chapter illustrations directly from your disc's INTER.BIN.",
    /* HdTexturesToolsFmt */ "Tools detected: span-ncnn-vulkan = %s, ffmpeg = %s",
    /* HdTexturesNeedAssets */ "Prepare the game from your ISO in the Game tab first so INTER.BIN is extracted.",
    /* HdTexturesNeedTools */ "Install ffmpeg (or span-ncnn-vulkan + ffmpeg) first to generate HD titlecards.",
    /* HdTexturesGenerate */ "Generate HD titlecards",
    /* HdTexturesCancel */ "Cancel",
    /* HdTexturesGenerating */ "Generating HD titlecards from INTER.BIN (you can cancel and resume later)...",
    /* HdTexturesDone */ "HD titlecards generation finished.",
    /* HdTexturesFailedFmt */ "HD titlecards failed (exit %d). Check the log for details.",
    /* HdTexturesOpenFolder */ "Open HD textures folder",
    /* HdTexturesOpenLog */ "Open HD textures log",

    /* ControlsIntro */ "Press «Change» and then the key or mouse button. It is saved for the "
                        "game; you can also rebind with F1 inside the game.",
    /* ActionColumn */ "Action",
    /* KeysColumn */ "Keys",
    /* NoBindings */ "(none)",
    /* PressAKey */ "press a key",
    /* Change */ "Change",
    /* RestoreDefaults */ "Restore defaults",
    /* SaveControls */ "Save controls",
    /* ControlsSaved */ "Controls saved for the game.",
    /* ControlsSaveFailed */ "Could not save the controls.",
    /* OpenControlsFile */ "View controls file",

    /* SaveIntro */ "The game saves to an 8 MB memory card. If the file does not exist, the game formats it the "
                    "first time it saves; your saves stay on your machine.",
    /* CardExists */ "The card exists.",
    /* CardMissing */ "No card yet: it is created when the game saves.",
    /* OpenSaveFolder */ "Open saves folder",
    /* ResetCard */ "Reset card",
    /* ResetWarning */ "The saves on that card will be deleted.",
    /* YesDelete */ "Yes, delete",
    /* Cancel */ "Cancel",
    /* QuickSavesHint */ "Quick saves (F5/F8) are separate and live in the data folder.",

    /* Play */ "Play",
    /* Stop */ "Stop",
    /* GameLogButton */ "Game log",
    /* GameClosedEarly */ "The game closed on start. Open «Game log» to see why.",
    /* GameOpenHint */ "The game is open in its own window.",

    /* UpdateCheck */ "Check for updates",
    /* UpdateChecking */ "Checking for updates...",
    /* UpdateAvailableFmt */ "Version %s is available (you have %s).",
    /* UpdateUpToDateFmt */ "Launcher %s is up to date.",
    /* UpdateInstall */ "Download and update",
    /* UpdateDownloading */ "Downloading update...",
    /* UpdateApplying */ "Installing update...",
    /* UpdateRestarting */ "Restarting launcher...",
    /* UpdateErrorFmt */ "Update failed: %s",
    /* UpdateUnsupported */ "Automatic updates work in the Windows package and the Linux AppImage.",

    /* CliGameStarted */ "game started",
    /* CliPrepareLaunchFailed */ "could not launch the preparation",
    /* HelpText */
    "OverEtheria launcher\n"
    "\n"
    "Usage: overetheria-launcher [options]\n"
    "  --version             print the version and exit\n"
    "  --data-dir            print the data folder and exit\n"
    "  --print-paths         print the resolved paths and exit\n"
    "  --check-iso <file>    check an ISO image (0 = recognized)\n"
    "  --last-progress <log> print the last preparation progress\n"
    "  --prepare <iso> [--game <dir>]  prepare the game from the console\n"
    "  --play                start the prepared game\n"
    "  --lang en|es          set the interface language\n"
    "  --help                show this help\n"
    "\n"
    "Environment: OE_LANG=en|es sets the language when --lang is absent.\n",

    /* IsoNotFound */ "The file does not exist.",
    /* IsoTooSmall */ "The file is too small to be a PS2 ISO.",
    /* IsoCannotOpen */ "The file cannot be opened (permissions?).",
    /* IsoNotIso9660 */ "It does not look like an ISO 9660 (missing volume descriptor).",
    /* IsoCannotReadRoot */ "The ISO root directory cannot be read.",
    /* IsoCannotReadCnf */ "SYSTEM.CNF cannot be read from the ISO.",
    /* IsoOtherGame */ "The ISO belongs to another game (SYSTEM.CNF names neither SLES_537.68 nor SLPM_660.33).",
    /* IsoNoCnf */ "The ISO has no SYSTEM.CNF; it does not look like a PS2 disc.",
    /* IsoRecognizedPal */ "Sword of Etheria (PAL) recognized.",
    /* IsoRecognizedJp */ "Oz / The Sword of Etheria (Japan) recognized.",

    /* PickIsoTitle */ "Choose your copy of Sword of Etheria",
    /* PickIsoFilter */ "Disc image (*.iso)",
    /* PickAllFiles */ "All files",

    /* GameNotBuilt */ "The game is not built yet: use «Prepare game».",
    /* GameStartFailed */ "Could not start the game.",

    /* BindingDpadUp */ "D-pad up",
    /* BindingDpadDown */ "D-pad down",
    /* BindingDpadLeft */ "D-pad left",
    /* BindingDpadRight */ "D-pad right",
    /* BindingLeftUp */ "Left stick up",
    /* BindingLeftDown */ "Left stick down",
    /* BindingLeftLeft */ "Left stick left",
    /* BindingLeftRight */ "Left stick right",
    /* BindingRightUp */ "Right stick up",
    /* BindingRightDown */ "Right stick down",
    /* BindingRightLeft */ "Right stick left",
    /* BindingRightRight */ "Right stick right",
    /* BindingCross */ "Cross (confirm, jump)",
    /* BindingCircle */ "Circle",
    /* BindingSquare */ "Square (attack)",
    /* BindingTriangle */ "Triangle",
    /* BindingL1 */ "L1",
    /* BindingR1 */ "R1",
    /* BindingL2 */ "L2",
    /* BindingR2 */ "R2",
    /* BindingL3 */ "L3 (stick click)",
    /* BindingR3 */ "R3 (stick click)",
    /* BindingStart */ "Start (pause)",
    /* BindingSelect */ "Select",
    /* BindingRoll */ "Dodge (hold)",
    /* BindingRage */ "Rage (L3+R3)",
};

constexpr Catalog kEs = {
    /* StatusReady */ "listo para jugar",
    /* StatusNotReady */ "falta preparar",
    /* LanguageLabel */ "Idioma:",

    /* TabGame */ "Juego",
    /* TabVideo */ "Video",
    /* TabControls */ "Controles",
    /* TabSave */ "Guardado",

    /* GameIntro */ "Elegí tu copia de Sword of Etheria. Comprobamos el disco y preparamos el juego en tu "
                    "equipo: el ISO no se sube a ningún lado y, cuando termina, ya no lo necesitás.",
    /* ChooseIso */ "Elegir ISO...",
    /* Check */ "Comprobar",
    /* NoFileChosen */ "ningún archivo elegido",
    /* ChooseIsoHint */ "Elegí el archivo y pulsá «Comprobar».",
    /* GameFolderLabel */ "Carpeta del motor del juego",
    /* GameReady */ "El juego está preparado.",
    /* GameNotReady */ "Todavía falta preparar el juego.",
    /* RuntimeUpdateAvailable */ "Hay una actualización del runtime disponible (mejoras de rendimiento y correcciones). Pulsá «Actualizar runtime» para recompilar sin volver a extraer el ISO.",
    /* UpdateRuntime */ "Actualizar runtime",
    /* PrepareGame */ "Preparar juego",
    /* PrepareStarting */ "Preparando el juego: puede tardar varios minutos.",
    /* PrepareStartFailed */ "No se pudo empezar la preparación (revisá el registro).",
    /* PrepareProgressFallback */ "preparando el juego",
    /* OpenLog */ "Abrir registro",
    /* PrepareLogHeader */ "Registro de la preparación",
    /* NoLogs */ "Sin registros todavía.",
    /* GameContentLabel */ "Contenido del juego (el ISO extraído)",
    /* ContentExtractedFmt */ "Extraído: %zu archivos, %.1f GB (el ISO ya no hace falta).",
    /* ContentNotExtracted */ "Sin extraer: «Preparar juego» copia el contenido del ISO una sola vez.",
    /* OpenContentFolder */ "Abrir carpeta del contenido",
    /* PrepareDone */ "Listo: el juego está preparado.",
    /* PrepareDoneNoExe */ "La preparación terminó pero falta el ejecutable del juego. Revisá el registro.",
    /* PrepareFailedFmt */ "La preparación no terminó (código %s). Revisá el registro para ver qué pasó.",

    /* InternalResolution */ "Resolución interna",
    /* ResolutionHint */ "1x es la resolución de la consola; 2x-3x se ven más nítidos y piden más GPU; 4x-6x piden una GPU potente.",
    /* Fullscreen */ "Pantalla completa",
    /* Widescreen */ "Panorámico (16:9)",
    /* WidescreenHint */ "Hor+ amplía la vista en vez de estirarla; el HUD 2D queda en 4:3 por defecto.",
    /* HudMode */ "Capa de HUD",
    /* Hud43 */ "4:3 segura (centrada)",
    /* HudWide */ "Ancho completo",
    /* HudHint */ "Sólo con panorámico: mantené el HUD, los textos y los videos 2D en un área 4:3 centrada o extendelos a los bordes.",
    /* VideoFormat */ "Formato de video",
    /* VideoFormatHint */ "El juego también lo pregunta la primera vez; esta opción manda.",
    /* PresentationFilter */ "Filtro de presentación",
    /* FilterInteger */ "Entero (nítido)",
    /* FilterBilinear */ "Bilineal (suave)",
    /* FilterCas */ "CAS (nítido)",
    /* FilterHint */ "Filtra la imagen mostrada en la ventana; el cuadro interno no cambia.",
    /* UpscaleFmvHud */ "Upscale FMV y HUD",
    /* UpscaleFmvHudHint */ "Upscale en ejecución del muestreo 2D del video FMV, el HUD, los diálogos y los menús; el 3D usa la resolución interna. Apagado conserva el aspecto original; requiere resolución mayor que 1x y cuesta GPU en el video a pantalla completa.",
    /* FmvQualityMode */ "Calidad de FMV",
    /* FmvModeNone */ "Ninguno (original)",
    /* FmvModeRealtime */ "Tiempo real (deblock + FSR)",
    /* FmvModeHd */ "Pack HD (opcional)",
    /* FmvModeHint */ "Ninguno mantiene la salida original del runtime. Tiempo real aplica deblock MPEG-2 ligero y escalado adaptativo una vez por cuadro (y desacopla el remuestreo 2D pesado en 4x-6x). Pack HD busca videos preescalados en tu carpeta de datos y usa Tiempo real si faltan.",
    /* FmvHdPackStatusFmt */ "Pack HD: %d / 61 videos listos en %s",
    /* FmvHdPackMissing */ "Pack HD opcional aún no generado (~1,2-3 GB, ~25-40 min, reanudable). Mientras tanto, el modo HD usa Tiempo real automáticamente.",
    /* FmvHdToolsFmt */ "Herramienta detectada: ffmpeg = %s",
    /* FmvHdNeedFfmpeg */ "Instalá ffmpeg primero para generar los videos HD (Linux: sudo apt install ffmpeg). Sin ffmpeg, usá el modo Tiempo real.",
    /* FmvHdNeedAssets */ "Primero prepará el juego desde tu ISO en la pestaña Juego para extraer los videos.",
    /* FmvHdGenerate */ "Generar pack HD",
    /* FmvHdCancel */ "Cancelar",
    /* FmvHdGenerating */ "Generando videos HD (podés cancelar y reanudar cuando quieras)...",
    /* FmvHdDone */ "Generación del pack HD terminada.",
    /* FmvHdFailedFmt */ "Falló el pack HD (código %d). Revisá el log para más detalle.",
    /* FmvHdOpenFolder */ "Abrir carpeta HD",
    /* FmvHdOpenLog */ "Abrir log HD",
    /* HdTextures */ "Texturas 2D HD (tarjetas)",
    /* HdTexturesHint */ "Reemplazo opcional de texturas 2D de assets (ilustraciones de tarjetas de capítulo) con PNG de tu carpeta local hd-textures; las letras animadas del título no se tocan y está desactivado por defecto.",
    /* HdTexturesStatusFmt */ "Texturas HD: %d PNG en %s",
    /* HdTexturesMissing */ "Tarjetas HD opcionales aún sin generar. Pulsá «Generar tarjetas HD» abajo para extraer y escalar todas las ilustraciones de capítulo directamente desde INTER.BIN.",
    /* HdTexturesToolsFmt */ "Herramientas detectadas: span-ncnn-vulkan = %s, ffmpeg = %s",
    /* HdTexturesNeedAssets */ "Primero prepará el juego desde tu ISO en la pestaña Juego para extraer INTER.BIN.",
    /* HdTexturesNeedTools */ "Instalá ffmpeg (o span-ncnn-vulkan + ffmpeg) primero para generar las tarjetas HD.",
    /* HdTexturesGenerate */ "Generar tarjetas HD",
    /* HdTexturesCancel */ "Cancelar",
    /* HdTexturesGenerating */ "Generando tarjetas HD desde INTER.BIN (podés cancelar y reanudar cuando quieras)...",
    /* HdTexturesDone */ "Generación de tarjetas HD terminada.",
    /* HdTexturesFailedFmt */ "Fallaron las tarjetas HD (código %d). Revisá el log para más detalle.",
    /* HdTexturesOpenFolder */ "Abrir carpeta de texturas HD",
    /* HdTexturesOpenLog */ "Abrir log de texturas HD",

    /* ControlsIntro */ "Pulsá «Cambiar» y después la tecla o el botón del mouse. Se guarda para el juego; "
                        "también podés reasignar con F1 dentro del juego.",
    /* ActionColumn */ "Acción",
    /* KeysColumn */ "Teclas",
    /* NoBindings */ "(ninguna)",
    /* PressAKey */ "pulsá una tecla",
    /* Change */ "Cambiar",
    /* RestoreDefaults */ "Restaurar originales",
    /* SaveControls */ "Guardar controles",
    /* ControlsSaved */ "Controles guardados para el juego.",
    /* ControlsSaveFailed */ "No se pudieron guardar los controles.",
    /* OpenControlsFile */ "Ver archivo de controles",

    /* SaveIntro */ "El juego guarda en una memory card de 8 MB. Si el archivo no existe, el juego la "
                    "formatea al guardar por primera vez; las partidas quedan en tu equipo.",
    /* CardExists */ "La tarjeta existe.",
    /* CardMissing */ "Todavía no hay tarjeta: se crea al guardar.",
    /* OpenSaveFolder */ "Abrir carpeta de guardado",
    /* ResetCard */ "Restablecer tarjeta",
    /* ResetWarning */ "Se borran las partidas de esa tarjeta.",
    /* YesDelete */ "Sí, borrar",
    /* Cancel */ "Cancelar",
    /* QuickSavesHint */ "Las partidas rápidas (F5/F8) son aparte y quedan en la carpeta de datos.",

    /* Play */ "Jugar",
    /* Stop */ "Detener",
    /* GameLogButton */ "Registro del juego",
    /* GameClosedEarly */ "El juego se cerró al empezar. Abrí «Registro del juego» para ver el motivo.",
    /* GameOpenHint */ "El juego está abierto en su propia ventana.",

    /* UpdateCheck */ "Buscar actualizaciones",
    /* UpdateChecking */ "Buscando actualizaciones...",
    /* UpdateAvailableFmt */ "Hay una versión %s disponible (tenés %s).",
    /* UpdateUpToDateFmt */ "El launcher %s está actualizado.",
    /* UpdateInstall */ "Descargar y actualizar",
    /* UpdateDownloading */ "Descargando actualización...",
    /* UpdateApplying */ "Instalando actualización...",
    /* UpdateRestarting */ "Reiniciando el launcher...",
    /* UpdateErrorFmt */ "Falló la actualización: %s",
    /* UpdateUnsupported */ "La actualización automática funciona en el paquete de Windows y en el AppImage de Linux.",

    /* CliGameStarted */ "juego iniciado",
    /* CliPrepareLaunchFailed */ "no se pudo lanzar la preparación",
    /* HelpText */
    "Launcher de OverEtheria\n"
    "\n"
    "Uso: overetheria-launcher [opciones]\n"
    "  --version             imprime la versión y sale\n"
    "  --data-dir            imprime la carpeta de datos y sale\n"
    "  --print-paths         imprime las rutas resueltas y sale\n"
    "  --check-iso <archivo> comprueba una imagen ISO (0 = reconocida)\n"
    "  --last-progress <log> imprime el último progreso de la preparación\n"
    "  --prepare <iso> [--game <dir>]  prepara el juego desde la consola\n"
    "  --play                inicia el juego preparado\n"
    "  --lang en|es          fija el idioma de la interfaz\n"
    "  --help                muestra esta ayuda\n"
    "\n"
    "Entorno: OE_LANG=en|es fija el idioma cuando no hay --lang.\n",

    /* IsoNotFound */ "No existe el archivo indicado.",
    /* IsoTooSmall */ "El archivo es demasiado pequeño para ser un ISO de PS2.",
    /* IsoCannotOpen */ "No se puede abrir el archivo (¿permisos?).",
    /* IsoNotIso9660 */ "No parece un ISO 9660 (falta el volumen descriptor).",
    /* IsoCannotReadRoot */ "No se puede leer el directorio raíz del ISO.",
    /* IsoCannotReadCnf */ "No se puede leer SYSTEM.CNF del ISO.",
    /* IsoOtherGame */ "El ISO es de otro juego (SYSTEM.CNF no nombra SLES_537.68 ni SLPM_660.33).",
    /* IsoNoCnf */ "El ISO no tiene SYSTEM.CNF; no parece un disco de PS2.",
    /* IsoRecognizedPal */ "Sword of Etheria (PAL) reconocido.",
    /* IsoRecognizedJp */ "Oz / The Sword of Etheria (Japón) reconocido.",

    /* PickIsoTitle */ "Elegí tu copia de Sword of Etheria",
    /* PickIsoFilter */ "Imagen de disco (*.iso)",
    /* PickAllFiles */ "Todos los archivos",

    /* GameNotBuilt */ "El juego no está construido todavía: usá «Preparar juego».",
    /* GameStartFailed */ "No se pudo iniciar el juego.",

    /* BindingDpadUp */ "D-pad arriba",
    /* BindingDpadDown */ "D-pad abajo",
    /* BindingDpadLeft */ "D-pad izquierda",
    /* BindingDpadRight */ "D-pad derecha",
    /* BindingLeftUp */ "Stick izq. arriba",
    /* BindingLeftDown */ "Stick izq. abajo",
    /* BindingLeftLeft */ "Stick izq. izquierda",
    /* BindingLeftRight */ "Stick izq. derecha",
    /* BindingRightUp */ "Stick der. arriba",
    /* BindingRightDown */ "Stick der. abajo",
    /* BindingRightLeft */ "Stick der. izquierda",
    /* BindingRightRight */ "Stick der. derecha",
    /* BindingCross */ "Cruz (confirmar, saltar)",
    /* BindingCircle */ "Círculo",
    /* BindingSquare */ "Cuadrado (ataque)",
    /* BindingTriangle */ "Triángulo",
    /* BindingL1 */ "L1",
    /* BindingR1 */ "R1",
    /* BindingL2 */ "L2",
    /* BindingR2 */ "R2",
    /* BindingL3 */ "L3 (stick pulsado)",
    /* BindingR3 */ "R3 (stick pulsado)",
    /* BindingStart */ "Start (pausa)",
    /* BindingSelect */ "Select",
    /* BindingRoll */ "Esquivar (mantener)",
    /* BindingRage */ "Furia (L3+R3)",
};

static_assert(kEn.size() == static_cast<std::size_t>(Key::Count), "English catalog is not complete");
static_assert(kEs.size() == static_cast<std::size_t>(Key::Count), "Spanish catalog is not complete");

Lang g_language = Lang::En;

}  // namespace

void set_language(Lang lang) { g_language = lang; }

Lang language() { return g_language; }

const char *tr(Key key) {
    const auto index = static_cast<std::size_t>(key);
    if (index >= static_cast<std::size_t>(Key::Count)) return "";
    const char *text = g_language == Lang::Es ? kEs[index] : kEn[index];
    if (text == nullptr || text[0] == '\0') text = kEn[index];
    return text == nullptr ? "" : text;
}

Lang parse_language(std::string_view text) {
    std::string tag;
    for (char c : text) {
        if (c == '-' || c == '_' || c == '.' || c == ' ')
            break;
        if (tag.size() >= 8) break;
        tag += static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    }
    if (tag == "es" || tag == "spa" || tag == "spanish" || tag == "espanol" || tag == "español") return Lang::Es;
    return Lang::En;
}

Lang detect_system_language() {
#ifdef _WIN32
    const LANGID id = GetUserDefaultUILanguage();
    // Primary language identifier: 0x0A is Spanish.
    if ((id & 0x03FF) == 0x000A) return Lang::Es;
    return Lang::En;
#else
    for (const char *name : {"LC_ALL", "LC_MESSAGES", "LANG"}) {
        const char *value = std::getenv(name);
        if (value == nullptr || value[0] == '\0') continue;
        return parse_language(value);
    }
    return Lang::En;
#endif
}

const char *language_code(Lang lang) { return lang == Lang::Es ? "es" : "en"; }

}  // namespace oe::i18n

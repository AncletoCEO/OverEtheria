#pragma once

#include <cstddef>
#include <string_view>

namespace oe::i18n {

enum class Lang { En, Es };

enum class Key {
    // Header and status
    StatusReady,
    StatusNotReady,
    LanguageLabel,

    // Tabs
    TabGame,
    TabVideo,
    TabControls,
    TabSave,

    // Game tab
    GameIntro,
    ChooseIso,
    Check,
    NoFileChosen,
    ChooseIsoHint,
    GameFolderLabel,
    GameReady,
    GameNotReady,
    RuntimeUpdateAvailable,
    UpdateRuntime,
    PrepareGame,
    PrepareStarting,
    PrepareStartFailed,
    PrepareProgressFallback,
    OpenLog,
    PrepareLogHeader,
    NoLogs,
    GameContentLabel,
    ContentExtractedFmt,
    ContentNotExtracted,
    OpenContentFolder,
    PrepareDone,
    PrepareDoneNoExe,
    PrepareFailedFmt,

    // Video tab
    InternalResolution,
    ResolutionHint,
    Fullscreen,
    Widescreen,
    WidescreenHint,
    HudMode,
    Hud43,
    HudWide,
    HudHint,
    VideoFormat,
    VideoFormatHint,
    PresentationFilter,
    FilterInteger,
    FilterBilinear,
    FilterCas,
    FilterHint,
    UpscaleFmvHud,
    UpscaleFmvHudHint,
    FmvQualityMode,
    FmvModeNone,
    FmvModeRealtime,
    FmvModeHd,
    FmvModeHint,
    FmvHdPackStatusFmt,
    FmvHdPackMissing,
    FmvHdToolsFmt,
    FmvHdNeedFfmpeg,
    FmvHdNeedAssets,
    FmvHdGenerate,
    FmvHdCancel,
    FmvHdGenerating,
    FmvHdDone,
    FmvHdFailedFmt,
    FmvHdOpenFolder,
    FmvHdOpenLog,
    HdTextures,
    HdTexturesHint,
    HdTexturesStatusFmt,
    HdTexturesMissing,
    HdTexturesToolsFmt,
    HdTexturesNeedAssets,
    HdTexturesNeedTools,
    HdTexturesGenerate,
    HdTexturesCancel,
    HdTexturesGenerating,
    HdTexturesDone,
    HdTexturesFailedFmt,
    HdTexturesOpenFolder,
    HdTexturesOpenLog,

    // Controls tab
    ControlsIntro,
    ActionColumn,
    KeysColumn,
    NoBindings,
    PressAKey,
    Change,
    RestoreDefaults,
    SaveControls,
    ControlsSaved,
    ControlsSaveFailed,
    OpenControlsFile,

    // Save tab
    SaveIntro,
    CardExists,
    CardMissing,
    OpenSaveFolder,
    ResetCard,
    ResetWarning,
    YesDelete,
    Cancel,
    QuickSavesHint,

    // Bottom bar
    Play,
    Stop,
    GameLogButton,
    GameClosedEarly,
    GameOpenHint,

    // Launcher updates
    UpdateCheck,
    UpdateChecking,
    UpdateAvailableFmt,
    UpdateUpToDateFmt,
    UpdateInstall,
    UpdateDownloading,
    UpdateApplying,
    UpdateRestarting,
    UpdateErrorFmt,
    UpdateUnsupported,

    // Command line
    CliGameStarted,
    CliPrepareLaunchFailed,
    HelpText,

    // ISO checks
    IsoNotFound,
    IsoTooSmall,
    IsoCannotOpen,
    IsoNotIso9660,
    IsoCannotReadRoot,
    IsoCannotReadCnf,
    IsoOtherGame,
    IsoNoCnf,
    IsoRecognizedPal,
    IsoRecognizedJp,

    // File dialog
    PickIsoTitle,
    PickIsoFilter,
    PickAllFiles,

    // Runtime errors
    GameNotBuilt,
    GameStartFailed,

    // Binding labels
    BindingDpadUp,
    BindingDpadDown,
    BindingDpadLeft,
    BindingDpadRight,
    BindingLeftUp,
    BindingLeftDown,
    BindingLeftLeft,
    BindingLeftRight,
    BindingRightUp,
    BindingRightDown,
    BindingRightLeft,
    BindingRightRight,
    BindingCross,
    BindingCircle,
    BindingSquare,
    BindingTriangle,
    BindingL1,
    BindingR1,
    BindingL2,
    BindingR2,
    BindingL3,
    BindingR3,
    BindingStart,
    BindingSelect,
    BindingRoll,
    BindingRage,

    Count
};

void set_language(Lang lang);
Lang language();
const char *tr(Key key);
Lang parse_language(std::string_view text);
Lang detect_system_language();
const char *language_code(Lang lang);

}  // namespace oe::i18n

from assistant_core.document_library_store import DocumentLibraryStore
from assistant_core.error_log import ErrorLogStore
from assistant_core.legacy_music import LegacyMusicBridge
from assistant_core.settings import AppSettings
from assistant_plugins.builtin.document_library import DocumentLibraryPlugin
from assistant_plugins.builtin.music_media import MusicMediaPlugin
from assistant_plugins.builtin.notes import NotesPlugin
from assistant_plugins.builtin.stubs import DatabasePlugin, YoutubePlugin
from assistant_plugins.builtin.web_search import WebSearchPlugin
from assistant_plugins.builtin.workspace_files import WorkspaceFilesPlugin


def build_builtin_plugins(
    settings: AppSettings,
    error_log: ErrorLogStore | None = None,
    music_bridge: LegacyMusicBridge | None = None,
    document_store: DocumentLibraryStore | None = None,
):
    bridge = music_bridge or LegacyMusicBridge(settings, error_log)
    plugins = []
    if document_store is not None and settings.document_library_enabled:
        plugins.append(DocumentLibraryPlugin(document_store))
    plugins.extend(
        [
            WebSearchPlugin(),
            WorkspaceFilesPlugin(),
            NotesPlugin(),
            DatabasePlugin(),
            YoutubePlugin(),
            MusicMediaPlugin(bridge),
        ]
    )
    return plugins

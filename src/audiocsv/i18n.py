"""Message catalogue for the spoken and printed user interface.

AudioCSV talks to its users through speech synthesis, so every sentence that
can be spoken lives here, in English and in Italian. The public Python API and
the documentation are in English; the language of the interface is chosen with
:func:`set_language`, the ``--lang`` command-line option, the ``AUDIOCSV_LANG``
environment variable or, failing those, the system locale.

The catalogue is a plain dictionary rather than a gettext database on purpose:
it has no build step, it is easy for non-programmers to translate, and the test
suite checks that every language defines every key with the same placeholders.
"""

from __future__ import annotations

import locale
import os
import string

SUPPORTED_LANGUAGES: tuple[str, ...] = ("en", "it")
DEFAULT_LANGUAGE = "en"

MESSAGES: dict[str, dict[str, str]] = {
    "en": {
        # Prompts and configuration dialogue
        "prompt_csv": "Enter the path of the CSV file with the data.",
        "prompt_column": "Enter the name of the column to sonify. Separate several columns with commas.",
        "prompt_speed": "Choose the scan speed from 1 to 6.",
        "invalid_speed_int": "Invalid value. Enter a whole number from 1 to 6.",
        "invalid_speed_range": "Invalid value. Enter a number from 1 to 6.",
        "not_specified": "not specified",
        "config_loaded_summary": "Configuration loaded from {path}. File: {file}. Columns: {columns}. Speed: {speed}.",
        "config_loaded_from": "Configuration loaded from {path}.",
        "config_choice": (
            "Press Enter or Y to use this configuration. "
            "Press A to load another configuration file. "
            "Press M to ignore it and enter file, column and speed manually."
        ),
        "config_confirmed": "Configuration confirmed.",
        "config_ignored": "Configuration ignored. Continuing with manual input.",
        "prompt_config_path": "Enter the path of the new JSON configuration file.",
        "empty_path_cancelled": "Empty path. Operation cancelled.",
        "config_load_error": "Error while loading the configuration: {error}",
        "new_config_loaded": "New configuration loaded.",
        "invalid_choice": "Invalid answer. Use Enter, Y, A or M.",
        "auto_config_ignored": "Warning: automatic configuration ignored: {path}. Reason: {error}",
        "config_saved": "Configuration saved to {path}.",
        "autosave_done": "Last configuration saved automatically to {path}.",
        "autosave_failed": "Warning: could not save the automatic configuration: {error}",
        "audio_exported": "Audio exported to {path}.",
        "data_loaded": "Data loaded successfully.",
        "error": "Error: {error}",
        "interrupted": "Program interrupted.",
        "voice_interrupted": "Speech interrupted.",
        # Dataset description
        "dataset_header": "File: {file}. Data points: {n}.",
        "series_description": (
            "Column {name}: {valid} valid numeric values. "
            "Missing or non-numeric values: {missing}. "
            "Minimum: {min}. Maximum: {max}. Mean: {mean}. Standard deviation: {std}."
        ),
        "series_clipped": "{count} values outside the range from {low} to {high} are clipped to the extremes of the pitch range.",
        "x_axis_info": "Horizontal axis: column {name}, from {start} to {end}.",
        "reference_info": "Reference tone: {label}, value {value}, frequency {freq} hertz.",
        "ref_mean": "mean",
        "ref_median": "median",
        "ref_zero": "zero",
        "ref_value": "fixed value",
        "position": "Point {pos} of {n}.",
        "position_x": "{name} {value}.",
        "position_series": "{name}: value {value}, frequency {freq} hertz.",
        "position_missing": "{name}: missing value.",
        # Interactive interface
        "window_title": "AudioCSV data sonification",
        "main_menu": (
            "Main menu. Press S for automatic scan, P for step by step, I for information about the data, "
            "V to change speed, E to export audio, C to save the configuration, "
            "Control to stop the voice, Q to quit."
        ),
        "scan_start": (
            "Automatic scan started. Press Control to stop the voice, Q to stop, Space to pause, "
            "numbers from 1 to 6 to change speed during the scan."
        ),
        "scan_stopped": "Scan stopped.",
        "scan_paused": "Scan paused.",
        "scan_resumed": "Scan resumed.",
        "scan_completed": "Scan completed.",
        "speed_set": "Speed {speed}.",
        "step_mode": (
            "Step by step mode. Press F or right arrow to go forward, D or left arrow to go back, "
            "or use the mouse: right click or wheel down forward, left click or wheel up back, "
            "middle click for information. Press Control to stop the voice, I for information, "
            "R to repeat the sound, Q to return to the menu."
        ),
        "end_of_data": "The data are finished.",
        "start_of_data": "You are already at the first point.",
        "back_to_menu": "Back to the main menu.",
        "speed_prompt": (
            "Current speed {speed}. Press a number from 1 to 6 to change it. "
            "Press Control to stop the voice. Press Escape or Q to cancel."
        ),
        "speed_cancelled": "Speed change cancelled.",
        "speed_changed": "Speed set to {speed}.",
        "invalid_key": "Invalid key. Press a number from 1 to 6.",
        "export_started": "Audio export started in the background.",
        "export_in_progress": "An audio export is already in progress.",
        "export_waiting": "Waiting for the audio export to finish before closing.",
        "midi_channel_limit": "MIDI export needs {needed} melodic channels, but only {limit} are available.",
        "cfg_not_finite": "Configuration value '{field}' must be a finite number.",
        "export_error": "Error during audio export: {error}",
        "config_save_error": "Error while saving the configuration: {error}",
        # Errors raised by the library
        "file_not_found": "File not found: {path}",
        "column_not_found": "Column '{column}' not found. Available columns: {available}",
        "no_numeric": "Column '{column}' contains no valid numeric values.",
        "no_rows": "No row contains valid numeric values in the selected columns.",
        "x_not_usable": "The horizontal axis column '{column}' contains neither numbers nor dates.",
        "config_not_found": "Configuration not found: {path}",
        "config_not_object": "The configuration file does not contain a valid JSON object.",
        "wav_too_large": (
            "The WAV file would be {size:.1f} GB, above the 4 GB limit of the format. "
            "Use a .flac or .mid output, a higher speed or fewer data points."
        ),
        "flac_requires_soundfile": 'FLAC export requires the optional package soundfile: pip install "audiocsv[flac]"',
        "unsupported_format": "Unsupported output format '{suffix}'. Use .wav, .flac or .mid.",
        "missing_dependency": 'Missing optional package {package}. Install it with: pip install "audiocsv[interactive]"',
        "cfg_freq_positive": "Frequencies must be greater than zero.",
        "cfg_freq_order": "The minimum frequency must be lower than the maximum frequency.",
        "cfg_freq_nyquist": "The maximum frequency must be lower than half the sample rate ({limit} Hz).",
        "cfg_volume": "The volume must be greater than 0 and at most 1.",
        "cfg_channels": "The number of pygame channels must be at least 1.",
        "cfg_sample_rate": "The export sample rate must be at least 8000 Hz.",
        "cfg_duration": "The base duration must be positive.",
        "cfg_fade": "The fade duration must be zero or positive.",
        "cfg_choice": "Invalid value '{value}' for {field}. Allowed values: {allowed}.",
        "cfg_percentiles": "Percentiles must satisfy 0 <= low < high <= 100.",
        "cfg_timbres": "At least one timbre is required.",
        "cfg_reference": "The reference must be mean, median, zero or a number.",
        "cfg_reference_level": "The reference level must be between 0 and 0.5.",
        "speed_range": "The speed must be between 1 and 6.",
        "rows_dropped": "Rows removed because they contain no value or no valid horizontal-axis value: {count}.",
        "date_order_dmy": "Dates with slashes were read as day, month, year. Use --date-order mdy to read them as month, day, year.",
        "date_order_mdy": "Dates with slashes were read as month, day, year. Use --date-order dmy to read them as day, month, year.",
        "reference_below": "The reference value is below the range of the data, so it is heard at the lowest pitch.",
        "reference_above": "The reference value is above the range of the data, so it is heard at the highest pitch.",
        "csv_empty": "The file {path} is empty.",
        "csv_unreadable": "The file {path} cannot be read as CSV: {error}",
        "csv_encoding": "The file cannot be decoded with the encoding {encoding}.",
        "csv_encoding_unknown": "Unknown text encoding '{encoding}'.",
        "column_not_found_sep": (
            "Column '{column}' not found. The file seems to use another separator: the only column read is '{available}'. "
            "Use --sep auto, or --sep followed by the separator, for example --sep ';'."
        ),
        "cfg_type_number": "Configuration value '{field}' must be a number, not '{value}'.",
        "cfg_type_integer": "Configuration value '{field}' must be a whole number, not '{value}'.",
        "cfg_type_text": "Configuration value '{field}' has an invalid value '{value}'.",
        "cfg_type_bool": "Configuration value '{field}' must be true or false, not '{value}'.",
        "voice_unavailable": (
            "Warning: speech synthesis is not available ({error}). Messages will only be printed. "
            "See the installation notes for pyttsx3 and the speech engine of your system."
        ),
        "speed_default": "No speed given: using speed {speed}.",
        "number_power_of_ten": "{mantissa} times ten to the power of {exponent}",
        "no_input": "No answer received: the input has ended. Give the missing values as command-line options.",
    },
    "it": {
        "prompt_csv": "Inserire il percorso del file CSV con i dati.",
        "prompt_column": "Inserire il nome della colonna da sonificare. Separare più colonne con una virgola.",
        "prompt_speed": "Scegliere la velocità di scansione da 1 a 6.",
        "invalid_speed_int": "Valore non valido. Inserire un numero intero da 1 a 6.",
        "invalid_speed_range": "Valore non valido. Inserire un numero da 1 a 6.",
        "not_specified": "non specificato",
        "config_loaded_summary": "Configurazione caricata da {path}. File: {file}. Colonne: {columns}. Velocità: {speed}.",
        "config_loaded_from": "Configurazione caricata da {path}.",
        "config_choice": (
            "Premere Invio oppure S per usare questa configurazione. "
            "Premere A per caricare un altro file di configurazione. "
            "Premere M per ignorarla e inserire manualmente file, colonna e velocità."
        ),
        "config_confirmed": "Configurazione confermata.",
        "config_ignored": "Configurazione ignorata. Procedo con l'inserimento manuale.",
        "prompt_config_path": "Inserire il percorso del nuovo file JSON di configurazione.",
        "empty_path_cancelled": "Percorso vuoto. Operazione annullata.",
        "config_load_error": "Errore nel caricamento della configurazione: {error}",
        "new_config_loaded": "Nuova configurazione caricata.",
        "invalid_choice": "Risposta non valida. Usare Invio, S, A oppure M.",
        "auto_config_ignored": "Avviso: configurazione automatica ignorata: {path}. Motivo: {error}",
        "config_saved": "Configurazione salvata in {path}.",
        "autosave_done": "Ultima configurazione salvata automaticamente in {path}.",
        "autosave_failed": "Avviso: impossibile salvare la configurazione automatica: {error}",
        "audio_exported": "Audio esportato in {path}.",
        "data_loaded": "Dati caricati correttamente.",
        "error": "Errore: {error}",
        "interrupted": "Programma interrotto.",
        "voice_interrupted": "Sintesi vocale interrotta.",
        "dataset_header": "File: {file}. Numero di punti: {n}.",
        "series_description": (
            "Colonna {name}: {valid} valori numerici validi. "
            "Valori mancanti o non numerici: {missing}. "
            "Minimo: {min}. Massimo: {max}. Media: {mean}. Deviazione standard: {std}."
        ),
        "series_clipped": "{count} valori fuori dall'intervallo da {low} a {high} sono limitati agli estremi della gamma di frequenze.",
        "x_axis_info": "Asse orizzontale: colonna {name}, da {start} a {end}.",
        "reference_info": "Tono di riferimento: {label}, valore {value}, frequenza {freq} hertz.",
        "ref_mean": "media",
        "ref_median": "mediana",
        "ref_zero": "zero",
        "ref_value": "valore fisso",
        "position": "Dato {pos} di {n}.",
        "position_x": "{name} {value}.",
        "position_series": "{name}: valore {value}, frequenza {freq} hertz.",
        "position_missing": "{name}: valore mancante.",
        "window_title": "Sonificatore dati AudioCSV",
        "main_menu": (
            "Menu principale. Premere S per scansione automatica, P per passo passo, I per informazioni sui dati, "
            "V per cambiare velocità, E per esportare l'audio, C per salvare la configurazione, "
            "Control per interrompere la voce, Q per uscire."
        ),
        "scan_start": (
            "Inizio scansione automatica. Premere Control per interrompere la voce, Q per interrompere, "
            "Spazio per pausa, numeri da 1 a 6 per cambiare velocità durante la scansione."
        ),
        "scan_stopped": "Scansione interrotta.",
        "scan_paused": "Scansione in pausa.",
        "scan_resumed": "Scansione ripresa.",
        "scan_completed": "Scansione completata.",
        "speed_set": "Velocità {speed}.",
        "step_mode": (
            "Modalità passo passo. Premere F o freccia destra per andare avanti, D o freccia sinistra per andare indietro, "
            "oppure usare il mouse: click destro o rotella giù avanti, click sinistro o rotella su indietro, "
            "click centrale per informazioni. Premere Control per interrompere la voce, I per informazioni, "
            "R per ripetere il suono, Q per tornare al menu."
        ),
        "end_of_data": "I dati sono finiti.",
        "start_of_data": "Sei già al primo dato.",
        "back_to_menu": "Ritorno al menu principale.",
        "speed_prompt": (
            "Velocità corrente {speed}. Premere un numero da 1 a 6 per cambiarla. "
            "Premere Control per interrompere la voce. Premere Escape o Q per annullare."
        ),
        "speed_cancelled": "Cambio velocità annullato.",
        "speed_changed": "Velocità impostata a {speed}.",
        "invalid_key": "Tasto non valido. Premere un numero da 1 a 6.",
        "export_started": "Esportazione audio avviata in background.",
        "export_in_progress": "È già in corso un’esportazione audio.",
        "export_waiting": "Attendo il completamento dell'esportazione prima di chiudere.",
        "midi_channel_limit": "L'esportazione MIDI richiede {needed} canali melodici, ma ne sono disponibili solo {limit}.",
        "cfg_not_finite": "Il parametro '{field}' deve essere un numero finito.",
        "export_error": "Errore durante l'esportazione audio: {error}",
        "config_save_error": "Errore durante il salvataggio della configurazione: {error}",
        "file_not_found": "File non trovato: {path}",
        "column_not_found": "Colonna '{column}' non trovata. Colonne disponibili: {available}",
        "no_numeric": "La colonna '{column}' non contiene valori numerici validi.",
        "no_rows": "Nessuna riga contiene valori numerici validi nelle colonne scelte.",
        "x_not_usable": "La colonna dell'asse orizzontale '{column}' non contiene né numeri né date.",
        "config_not_found": "Configurazione non trovata: {path}",
        "config_not_object": "Il file di configurazione non contiene un oggetto JSON valido.",
        "wav_too_large": (
            "Il file WAV sarebbe di {size:.1f} GB, oltre il limite di 4 GB del formato. "
            "Usare un'uscita .flac o .mid, una velocità maggiore o meno dati."
        ),
        "flac_requires_soundfile": 'L\'esportazione FLAC richiede il pacchetto opzionale soundfile: pip install "audiocsv[flac]"',
        "unsupported_format": "Formato di uscita '{suffix}' non supportato. Usare .wav, .flac o .mid.",
        "missing_dependency": 'Manca il pacchetto opzionale {package}. Installarlo con: pip install "audiocsv[interactive]"',
        "cfg_freq_positive": "Le frequenze devono essere maggiori di zero.",
        "cfg_freq_order": "La frequenza minima deve essere minore della frequenza massima.",
        "cfg_freq_nyquist": "La frequenza massima deve essere minore di metà del sample rate ({limit} Hz).",
        "cfg_volume": "Il volume deve essere maggiore di 0 e al massimo 1.",
        "cfg_channels": "Il numero di canali pygame deve essere almeno 1.",
        "cfg_sample_rate": "Il sample rate di esportazione deve essere almeno 8000 Hz.",
        "cfg_duration": "La durata base deve essere positiva.",
        "cfg_fade": "La durata della dissolvenza deve essere zero o positiva.",
        "cfg_choice": "Valore '{value}' non valido per {field}. Valori ammessi: {allowed}.",
        "cfg_percentiles": "I percentili devono rispettare 0 <= basso < alto <= 100.",
        "cfg_timbres": "Serve almeno un timbro.",
        "cfg_reference": "Il riferimento deve essere mean, median, zero oppure un numero.",
        "cfg_reference_level": "Il livello del riferimento deve essere compreso tra 0 e 0,5.",
        "speed_range": "La velocità deve essere compresa tra 1 e 6.",
        "rows_dropped": "Righe eliminate perché prive di valori o di un valore valido sull'asse orizzontale: {count}.",
        "date_order_dmy": "Le date con le barre sono state lette come giorno, mese, anno. Usare --date-order mdy per leggerle come mese, giorno, anno.",
        "date_order_mdy": "Le date con le barre sono state lette come mese, giorno, anno. Usare --date-order dmy per leggerle come giorno, mese, anno.",
        "reference_below": "Il valore di riferimento è sotto l'intervallo dei dati, perciò si sente alla nota più grave.",
        "reference_above": "Il valore di riferimento è sopra l'intervallo dei dati, perciò si sente alla nota più acuta.",
        "csv_empty": "Il file {path} è vuoto.",
        "csv_unreadable": "Il file {path} non può essere letto come CSV: {error}",
        "csv_encoding": "Il file non può essere decodificato con la codifica {encoding}.",
        "csv_encoding_unknown": "Codifica del testo sconosciuta: '{encoding}'.",
        "column_not_found_sep": (
            "Colonna '{column}' non trovata. Il file sembra usare un altro separatore: l'unica colonna letta è '{available}'. "
            "Usare --sep auto, oppure --sep seguito dal separatore, per esempio --sep ';'."
        ),
        "cfg_type_number": "Il parametro '{field}' deve essere un numero, non '{value}'.",
        "cfg_type_integer": "Il parametro '{field}' deve essere un numero intero, non '{value}'.",
        "cfg_type_text": "Il parametro '{field}' ha un valore non valido: '{value}'.",
        "cfg_type_bool": "Il parametro '{field}' deve essere true o false, non '{value}'.",
        "voice_unavailable": (
            "Attenzione: la sintesi vocale non è disponibile ({error}). I messaggi saranno solo stampati. "
            "Vedere le note di installazione per pyttsx3 e il motore vocale del sistema."
        ),
        "speed_default": "Nessuna velocità indicata: uso la velocità {speed}.",
        "number_power_of_ten": "{mantissa} per dieci alla {exponent}",
        "no_input": "Nessuna risposta ricevuta: l'input è terminato. Indicare i valori mancanti come opzioni da riga di comando.",
    },
}

_current_language: str | None = None


def _normalise(lang: str | None) -> str | None:
    if not lang:
        return None
    code = lang.strip().lower().replace("-", "_")[:2]
    return code if code in SUPPORTED_LANGUAGES else None


def detect_language() -> str:
    """Guess the interface language from ``AUDIOCSV_LANG`` or the system locale.

    Returns
    -------
    str
        ``"it"`` or ``"en"``; English is the fallback for every other locale.
    """
    explicit = _normalise(os.environ.get("AUDIOCSV_LANG"))
    if explicit:
        return explicit
    candidates = [os.environ.get(var) for var in ("LC_ALL", "LC_MESSAGES", "LANG")]
    try:
        candidates.append(locale.getlocale()[0])
    except (ValueError, TypeError):  # pragma: no cover - platform dependent
        pass
    for candidate in candidates:
        code = _normalise(candidate)
        if code:
            return code
    return DEFAULT_LANGUAGE


def set_language(lang: str | None) -> str:
    """Select the interface language.

    Parameters
    ----------
    lang
        ``"en"``, ``"it"`` or ``None`` to detect it automatically.

    Returns
    -------
    str
        The language actually selected.
    """
    global _current_language
    _current_language = _normalise(lang) or detect_language()
    return _current_language


def get_language() -> str:
    """Return the current interface language, detecting it on first use."""
    return _current_language or set_language(None)


def tr(key: str, lang: str | None = None, **kwargs: object) -> str:
    """Return the message ``key`` in the current (or given) language.

    Placeholders in the message are filled with ``kwargs``. Unknown keys raise
    :class:`KeyError`, which the test suite uses to catch typos.
    """
    language = _normalise(lang) or get_language()
    template = MESSAGES[language].get(key, MESSAGES[DEFAULT_LANGUAGE][key])
    return template.format(**kwargs)


def placeholders(template: str) -> set[str]:
    """Return the names of the ``{placeholders}`` used in ``template``."""
    return {field for _, field, _, _ in string.Formatter().parse(template) if field}


class AudioCSVError(ValueError):
    """Error with a message already translated for the end user."""

    def __init__(self, key: str, **kwargs: object) -> None:
        self.key = key
        self.params = kwargs
        super().__init__(tr(key, **kwargs))

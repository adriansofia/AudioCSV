"""Command-line entry point.

The CLI only collects options, resolves the session (defaults, then a saved
session, then explicit options, in increasing priority) and calls the library.
Options are in English; the Italian option names of AudioCSV 0.1 remain as
aliases so that existing scripts keep working.
"""

from __future__ import annotations

import argparse
import multiprocessing
import sys
from pathlib import Path

from . import __version__
from .config import (
    TIMBRES,
    Session,
    SonificationConfig,
    auto_config_candidates,
    default_auto_config_path,
    load_session,
    parse_reference,
)
from .data import DATE_ORDERS, describe_dataset, load_csv
from .export import export_audio, save_config
from .i18n import AudioCSVError, set_language, tr
from .mapping import NORMALIZATIONS, PAN_LAWS, PITCH_SCALES
from .voice import Voice

YES_ANSWERS = ("", "s", "si", "sì", "y", "yes")
DEFAULT_EXPORT_SPEED = 3
MANUAL_ANSWERS = ("m", "manual", "manuale", "i", "ignore", "ignora")
OTHER_ANSWERS = ("a", "altro", "other", "c", "carica", "load")


def read_answer() -> str:
    """Read one line from the terminal; a closed input (a script, a pipe) is reported clearly."""
    try:
        return input("> ").strip()
    except EOFError as exc:
        raise AudioCSVError("no_input") from exc


def ask(prompt: str, voice: Voice) -> str:
    """Speak a prompt and read one line from the terminal."""
    voice.say(prompt)
    return read_answer()


def ask_speed(voice: Voice) -> int:
    """Ask for a speed between 1 and 6 until a valid answer is given."""
    while True:
        answer = ask(tr("prompt_speed"), voice)
        try:
            speed = int(answer)
        except ValueError:
            voice.say(tr("invalid_speed_int"))
            continue
        if 1 <= speed <= 6:
            return speed
        voice.say(tr("invalid_speed_range"))


def split_columns(values: list[str] | None) -> list[str]:
    """Flatten repeated ``--column`` options and comma-separated lists."""
    columns: list[str] = []
    for value in values or []:
        columns.extend(part.strip() for part in value.split(",") if part.strip())
    return columns


def session_summary(session: Session, path: Path) -> str:
    """Spoken summary of a session found at start-up."""
    missing = tr("not_specified")
    return tr(
        "config_loaded_summary",
        path=path,
        file=session.file or missing,
        columns=", ".join(session.columns) or missing,
        speed=session.speed if session.speed is not None else missing,
    )


def find_initial_session(args: argparse.Namespace) -> tuple[Session | None, Path | None, bool]:
    """Return the session to start from, its path and whether it was found automatically."""
    if args.config:
        path = Path(args.config).expanduser().resolve()
        return load_session(path), path, False
    if args.ignore_auto_config:
        return None, None, False
    if args.file and args.column:
        # The command line already says what to sonify: a session left by an earlier run
        # must neither change the result nor stop a script to ask for confirmation.
        return None, None, False
    for candidate in auto_config_candidates(args.config_auto, args.file):
        if not candidate.expanduser().exists():
            continue
        try:
            session = load_session(candidate)
        except Exception as exc:
            print(tr("auto_config_ignored", path=candidate, error=exc))
            continue
        return session, candidate.expanduser().resolve(), True
    return None, None, False


def confirm_session(session: Session, path: Path, voice: Voice) -> tuple[Session | None, Path | None]:
    """Let the user accept, replace or ignore an automatically found session."""
    while True:
        voice.say(session_summary(session, path), interrupt=True)
        voice.say(tr("config_choice"))
        try:
            choice = input("> ").strip().lower()
        except EOFError:
            choice = ""  # no terminal: take the default answer, as Enter would

        if choice in YES_ANSWERS:
            voice.say(tr("config_confirmed"), interrupt=True)
            return session, path
        if choice in MANUAL_ANSWERS:
            voice.say(tr("config_ignored"), interrupt=True)
            return None, None
        if choice in OTHER_ANSWERS:
            text = ask(tr("prompt_config_path"), voice)
            if not text:
                voice.say(tr("empty_path_cancelled"), interrupt=True)
                continue
            new_path = Path(text).expanduser().resolve()
            try:
                new_session = load_session(new_path)
            except Exception as exc:
                voice.say(tr("config_load_error", error=exc), interrupt=True)
                continue
            voice.say(tr("new_config_loaded"), interrupt=True)
            return new_session, new_path
        voice.say(tr("invalid_choice"), interrupt=True)


def build_config(args: argparse.Namespace, session: Session | None) -> SonificationConfig:
    """Combine preset, saved session and command-line options."""
    if session is not None:
        config = session.config
        if args.preset == "legacy":
            legacy = SonificationConfig.legacy()
            config = SonificationConfig.from_dict(
                {
                    "pitch_scale": legacy.pitch_scale,
                    "pan_law": legacy.pan_law,
                    "legacy_single_point_left": legacy.legacy_single_point_left,
                    "keep_gaps": legacy.keep_gaps,
                },
                base=config,
            )
    else:
        config = SonificationConfig.legacy() if args.preset == "legacy" else SonificationConfig()
    overrides: dict[str, object] = {}
    for option, key in (
        ("freq_min", "f_min"),
        ("freq_max", "f_max"),
        ("volume", "volume"),
        ("pitch_scale", "pitch_scale"),
        ("pan_law", "pan_law"),
        ("normalization", "normalization"),
        ("sample_rate", "sample_rate"),
    ):
        value = getattr(args, option)
        if value is not None:
            overrides[key] = value
    if args.percentiles is not None:
        overrides["percentile_low"], overrides["percentile_high"] = args.percentiles
        overrides.setdefault("normalization", "percentile")
    if args.timbre:
        overrides["timbres"] = tuple(args.timbre)
    if args.reference is not None:
        overrides["reference"] = parse_reference(args.reference)
    if args.window:
        overrides["fullscreen"] = False
    if args.fullscreen:
        overrides["fullscreen"] = True
    config = SonificationConfig.from_dict(overrides, base=config)
    config.validate()
    return config


def build_parser() -> argparse.ArgumentParser:
    """Return the argument parser (also used to generate the documentation)."""
    parser = argparse.ArgumentParser(
        prog="audiocsv",
        description="Accessible sonification of numeric CSV columns through pitch and stereo position.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    data = parser.add_argument_group("data")
    data.add_argument("--file", "-f", dest="file", help="CSV file to sonify.")
    data.add_argument(
        "--column",
        "--colonna",
        "-c",
        dest="column",
        action="append",
        help="Column to sonify; repeat the option or separate names with commas for several columns.",
    )
    data.add_argument("--x-column", "--colonna-x", dest="x_column", help="Column used as horizontal axis (numbers or dates).")
    data.add_argument(
        "--sort-x",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Sort by the x column (default); use --no-sort-x to keep the file order.",
    )
    data.add_argument("--sep", help="Field separator, or 'auto' to detect it (default: auto).")
    data.add_argument("--decimal", help="Decimal mark: '.', ',' or 'auto' (default: auto, ',' for files separated by ';').")
    data.add_argument("--encoding", help="Text encoding of the CSV file (default: UTF-8, then Windows-1252).")
    data.add_argument(
        "--date-order",
        choices=DATE_ORDERS,
        help="How to read dates with slashes: dmy (day first), mdy (month first) or auto (default).",
    )

    sound = parser.add_argument_group("sound")
    sound.add_argument(
        "--speed",
        "--velocita",
        dest="speed",
        type=int,
        choices=range(1, 7),
        metavar="{1-6}",
        help="Scan speed from 1 (slowest) to 6.",
    )
    sound.add_argument(
        "--preset",
        choices=("default", "legacy"),
        default="default",
        help="'legacy' reproduces AudioCSV 0.1 (linear pitch and pan).",
    )
    sound.add_argument("--freq-min", type=float, help="Lowest frequency in Hz.")
    sound.add_argument("--freq-max", type=float, help="Highest frequency in Hz.")
    sound.add_argument("--volume", type=float, help="Volume from 0 to 1.")
    sound.add_argument("--pitch-scale", choices=PITCH_SCALES, help="Pitch mapping (default log).")
    sound.add_argument("--pan-law", choices=PAN_LAWS, help="Stereo pan law (default constant_power).")
    sound.add_argument("--normalization", choices=NORMALIZATIONS, help="How data are scaled to the pitch range.")
    sound.add_argument(
        "--percentiles",
        type=float,
        nargs=2,
        metavar=("LOW", "HIGH"),
        help="Percentiles for robust scaling, e.g. 2 98 (implies --normalization percentile).",
    )
    sound.add_argument(
        "--timbre", action="append", choices=TIMBRES, help="Timbre of each column, in order; repeat for several columns."
    )
    sound.add_argument("--reference", help="Soft reference tone: mean, median, zero, a number, or none.")
    sound.add_argument("--sample-rate", type=int, help="Sample rate of exported audio (default 44100).")

    session = parser.add_argument_group("sessions")
    session.add_argument("--config", help="Load a saved session (JSON).")
    session.add_argument("--config-auto", help="Extra path to search for an automatic session at start-up.")
    session.add_argument(
        "--ignore-auto-config",
        "--ignora-config-auto",
        dest="ignore_auto_config",
        action="store_true",
        help="Do not look for a saved session at start-up.",
    )
    session.add_argument(
        "--use-auto-config",
        "--usa-config-auto-senza-chiedere",
        dest="use_auto_config",
        action="store_true",
        help="Use an automatically found session without asking.",
    )
    session.add_argument(
        "--no-autosave",
        "--no-salva-auto",
        dest="no_autosave",
        action="store_true",
        help="Do not save the last valid session automatically.",
    )
    session.add_argument(
        "--save-config", "--salva-config", dest="save_config", help="Save the session to this file and continue."
    )

    output = parser.add_argument_group("output and interface")
    output.add_argument(
        "--export",
        "--esporta-wav",
        dest="export",
        help=f"Export to this file (.wav, .flac or .mid) and exit without opening the interface "
        f"(speed {DEFAULT_EXPORT_SPEED} unless --speed is given).",
    )
    output.add_argument("--no-voice", "--senza-voce", dest="no_voice", action="store_true", help="Disable speech synthesis.")
    output.add_argument("--lang", choices=("en", "it"), help="Language of speech and messages (default: system language).")
    output.add_argument("--window", "--finestra", dest="window", action="store_true", help="Use a window instead of full screen.")
    output.add_argument("--fullscreen", action="store_true", help="Force full screen.")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run AudioCSV; return the process exit code."""
    args = build_parser().parse_args(argv)
    set_language(args.lang)
    voice = Voice(active=not args.no_voice)
    audio = None
    try:
        session, session_path, automatic = find_initial_session(args)
        if session is not None and session_path is not None:
            if automatic and not args.use_auto_config:
                session, session_path = confirm_session(session, session_path, voice)
            elif automatic:
                voice.say(session_summary(session, session_path))
            else:
                voice.say(tr("config_loaded_from", path=session_path))

        config = build_config(args, session)
        file = args.file or (session.file if session else None) or ask(tr("prompt_csv"), voice)
        columns = (
            split_columns(args.column) or (session.columns if session else []) or split_columns([ask(tr("prompt_column"), voice)])
        )
        x_column = args.x_column or (session.x_column if session else None)
        speed = args.speed or (session.speed if session else None)
        if speed is None and args.export:
            speed = DEFAULT_EXPORT_SPEED
            voice.say(tr("speed_default", speed=speed))
        if speed is None:
            speed = ask_speed(voice)
        if not 1 <= int(speed) <= 6:
            raise AudioCSVError("speed_range")

        # Without a session the separator and decimal mark are detected from the file.
        csv_session = session if session is not None else Session(sep=None, decimal="auto")
        sep = csv_session.sep
        if args.sep is not None:
            sep = None if args.sep == "auto" else args.sep
        decimal = csv_session.decimal if args.decimal is None else args.decimal
        data = load_csv(
            file,
            columns,
            config,
            x_column=x_column,
            sort_by_x=csv_session.sort_by_x if args.sort_x is None else args.sort_x,
            sep=sep,
            decimal=decimal,
            encoding=args.encoding or csv_session.encoding,
            date_order=args.date_order or csv_session.date_order,
        )
        if args.save_config:
            voice.say(tr("config_saved", path=save_config(config, data, speed, args.save_config)))
        if not args.no_autosave:
            try:
                voice.say(tr("autosave_done", path=save_config(config, data, speed, default_auto_config_path())))
            except Exception as exc:
                voice.say(tr("autosave_failed", error=exc))
        if args.export:
            voice.say(tr("audio_exported", path=export_audio(data, config, speed, args.export)))
            return 0

        from .realtime_audio import AudioEngine
        from .ui_pygame import init_pygame, main_menu

        init_pygame(config)
        audio = AudioEngine(config)
        voice.say(tr("data_loaded"))
        voice.say(describe_dataset(data))
        main_menu(data, audio, voice, speed, config)
    except KeyboardInterrupt:
        voice.say(tr("interrupted"), interrupt=True)
        return 130
    except Exception as exc:
        voice.say(tr("error", error=exc), interrupt=True)
        return 1
    finally:
        if audio is not None:
            try:
                audio.stop()
            except Exception:
                pass
        if "pygame" in sys.modules:
            try:
                sys.modules["pygame"].quit()
            except Exception:
                pass
        voice.close()
    return 0


if __name__ == "__main__":  # pragma: no cover
    multiprocessing.freeze_support()
    sys.exit(main())

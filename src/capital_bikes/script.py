import argparse

from types import SimpleNamespace
from capital_bikes.config import config_utils as cfg_utils
from capital_bikes.utils.actions import Actions
import capital_bikes.data.db_utils as dbu


def main():
    parser = argparse.ArgumentParser(description="Capital bikes project")
    subparsers = parser.add_subparsers(dest="command", required=True)

    reload_parser = subparsers.add_parser(
        Actions.RELOAD_DB, help="Reload the database for rides."
    )
    reload_parser.add_argument(
        "--resolution",
        default=None,
        type=int,
        choices=[1, 2, 3, 4, 6, 8, 12, 24],
        help="The hourly resolution to aggregate rides.",
    )

    subparsers.add_parser(Actions.CLEAR_DB, help="Clear the databases.")

    cfg: SimpleNamespace = cfg_utils.load_config()

    args = parser.parse_args()

    match args.command:
        case Actions.RELOAD_DB:
            dbu.process_updates(args, cfg)
        case Actions.CLEAR_DB:
            dbu.process_updates(args, cfg)


if __name__ == "__main__":
    main()

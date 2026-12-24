"""backup and restore notes (plain or encrypted)"""

import pathlib
import subprocess
import tempfile

from _encryption import AgeEncryption
from _encryption import GPGEncryption
from _utils import EXIT_ERROR
from _utils import EXIT_OK
from _utils import expand_path
from _utils import prompt
from _utils import save_config


class Plugin:
    def __init__(self, ctx: dict):
        self.ctx = ctx

    def run(self) -> int:
        args = self.ctx['args']
        config = self.ctx['config']
        command = args.get('backup_command') or 'create'

        if command == 'restore':
            return self._restore()

        if command == 'configure':
            return self._configure()

        notes_dir = pathlib.Path(self.ctx['notes_dir'])
        backup_dir = expand_path(config.get('backup_dir', '~/notes_backups'))

        if not notes_dir.exists():
            print('notes directory does not exist')
            return EXIT_ERROR

        backup_dir.mkdir(parents=True, exist_ok=True)

        if args.get('encrypt', False):
            return self._backup_encrypted(notes_dir, backup_dir, config)
        return self._backup_plain(notes_dir, backup_dir)

    def _backup_plain(self, notes_dir: pathlib.Path, backup_dir: pathlib.Path) -> int:
        backup_file = backup_dir / 'notes_backup.tar.gz'
        try:
            subprocess.run(['tar', '-czf', str(backup_file), '-C', str(notes_dir.parent), notes_dir.name], check=True)
            print(f'backup created: {backup_file}')
        except subprocess.CalledProcessError:
            print('backup failed')
            return EXIT_ERROR
        return EXIT_OK

    def _backup_encrypted(self, notes_dir: pathlib.Path, backup_dir: pathlib.Path, config: dict) -> int:
        encryption_tool = config.get('encryption_tool', 'age')
        backup_file = backup_dir / 'notes_backup.tar.gz.enc'

        with tempfile.NamedTemporaryFile(suffix='.tar.gz', delete=False) as temp_file:
            temp_path = pathlib.Path(temp_file.name)
        try:
            subprocess.run(['tar', '-czf', str(temp_path), '-C', str(notes_dir.parent), notes_dir.name], check=True)
            success = False
            if encryption_tool == 'age':
                public_key = config.get('age_public_key', '')
                if not public_key:
                    print('age public key not configured in config')
                    return EXIT_ERROR
                success = AgeEncryption.encrypt_file(temp_path, backup_file, public_key)
            elif encryption_tool == 'gpg':
                recipient = config.get('gpg_recipient', '')
                success = GPGEncryption.encrypt_file(temp_path, backup_file, recipient)

            if success:
                print(f'encrypted backup created: {backup_file}')
                return EXIT_OK
            print('backup encryption failed')
            return EXIT_ERROR
        except subprocess.CalledProcessError:
            print('backup creation failed')
            return EXIT_ERROR
        finally:
            temp_path.unlink(missing_ok=True)

    def _restore(self) -> int:
        args = self.ctx['args']
        config = self.ctx['config']
        backup_dir = expand_path(config.get('backup_dir', '~/notes_backups'))
        encryption_tool = config.get('encryption_tool', 'age')
        encrypted_backup = backup_dir / 'notes_backup.tar.gz.enc'

        if not encrypted_backup.exists():
            print(f'no encrypted backup found at {encrypted_backup}')
            return EXIT_ERROR

        output_dir = expand_path(args['output_dir']) if args.get('output_dir') else backup_dir
        output_dir.mkdir(parents=True, exist_ok=True)

        decrypted_file = output_dir / 'notes_backup.tar.gz'
        try:
            success = False
            if encryption_tool == 'age':
                private_key = config.get('age_private_key', '')
                if not private_key:
                    print('age private key not configured in config')
                    return EXIT_ERROR
                success = AgeEncryption.decrypt_file(encrypted_backup, decrypted_file, private_key)
            elif encryption_tool == 'gpg':
                success = GPGEncryption.decrypt_file(encrypted_backup, decrypted_file)

            if success:
                print(f'backup decrypted to: {decrypted_file}')
                response = prompt('extract the decrypted archive? (y/N): ')
                if response.lower() == 'y':
                    extract_dir = output_dir / 'extracted_notes'
                    extract_dir.mkdir(parents=True, exist_ok=True)
                    subprocess.run(['tar', '-xzf', str(decrypted_file), '-C', str(extract_dir)], check=True)
                    print(f'archive extracted to: {extract_dir}')
                return EXIT_OK
            print('decryption failed')
            return EXIT_ERROR
        except subprocess.CalledProcessError as ex:
            print(f'extraction failed: {ex}')
            return EXIT_ERROR
        except FileNotFoundError:
            print(f'{encryption_tool} tool not found')
            return EXIT_ERROR

    def _configure(self) -> int:
        config = dict(self.ctx['config'])
        backup_dir = prompt(f'backup directory [{config.get("backup_dir", "~/notes_backups")}]: ') or config.get(
            'backup_dir', '~/notes_backups'
        )
        encryption_tool = config.get('encryption_tool', 'age')
        value = prompt(f'encryption tool (age/gpg) [{encryption_tool}]: ') or encryption_tool
        if value.lower() in ('age', 'gpg'):
            encryption_tool = value.lower()

        age_public_key = config.get('age_public_key', '')
        age_private_key = config.get('age_private_key', '')
        gpg_recipient = config.get('gpg_recipient', '')

        if encryption_tool == 'age':
            if not age_public_key:
                print('generating age keypair...')
                public_key, private_key = AgeEncryption.generate_keypair()
                if public_key:
                    age_public_key = public_key
                    age_private_key = private_key
                    print(f'generated age public key: {public_key}')
                    print('age private key will be stored in config for decryption')
                else:
                    age_public_key = prompt('age public key (leave empty to skip encryption): ')
                    age_private_key = prompt('age private key (leave empty to skip encryption): ')
            else:
                age_public_key = prompt('age public key (leave empty to skip encryption): ')
                age_private_key = prompt('age private key (leave empty to skip encryption): ')

        elif encryption_tool == 'gpg':
            if not gpg_recipient:
                print('generating gpg keypair...')
                gpg_name = prompt('gpg key name [Quick Notes]: ') or 'Quick Notes'
                gpg_email = prompt('gpg key email [notes@localhost]: ') or 'notes@localhost'
                recipient = GPGEncryption.generate_keypair(gpg_name, gpg_email)
                if recipient:
                    gpg_recipient = recipient
                    print(f'generated gpg key id: {recipient}')
                    print('gpg private key is stored in gpg keyring')
                else:
                    gpg_recipient = prompt('gpg recipient (leave empty for symmetric encryption): ')
            else:
                gpg_recipient = prompt('gpg recipient (leave empty for symmetric encryption): ')

        config.update(
            {
                'backup_dir': backup_dir,
                'encryption_tool': encryption_tool,
                'age_public_key': age_public_key,
                'age_private_key': age_private_key,
                'gpg_recipient': gpg_recipient,
            }
        )
        save_config(self.ctx, config)
        print('backup config saved')
        return EXIT_OK


def register(parser) -> None:
    subparsers = parser.add_subparsers(dest='backup_command')

    create_parser = subparsers.add_parser('create', help='create a backup (default)')
    create_parser.add_argument('--encrypt', action='store_true', help='encrypt backup')

    restore_parser = subparsers.add_parser('restore', help='decrypt and optionally extract a backup')
    restore_parser.add_argument('--output-dir', help='output directory for decrypted files (default: backup directory)')

    subparsers.add_parser('configure', help='interactively configure backup/encryption settings')


def run(ctx: dict) -> int:
    return Plugin(ctx).run()


if __name__ == '__main__':
    import json
    import sys

    sys.exit(run(json.load(sys.stdin)))
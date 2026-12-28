"""Elenco delle conversazioni e salvataggio facoltativo delle loro password, protette dal sistema operativo.

- Mac: Portachiavi, tramite il comando di sistema `security`.
- Windows: file cifrato con DPAPI (leggibile solo dall'utente di Windows che l'ha salvato).
- Altri sistemi: non disponibile, la password resta solo in memoria.

I nomi delle conversazioni stanno invece in un file JSON leggibile, nella cartella dati dell'utente.
"""
import base64
import json
import os
import subprocess
import sys

SERVICE = 'EasyCrypt'
ACCOUNT = 'password'  # fino alla 1.0.15 c'era una sola password per tutta l'app


def available():
    return sys.platform in ('darwin', 'win32')


def load(account=ACCOUNT):
    """Password salvata, oppure stringa vuota."""
    try:
        if sys.platform == 'darwin':
            result = subprocess.run(
                ['security', 'find-generic-password', '-s', SERVICE, '-a', account, '-w'],
                capture_output=True, text=True,
            )
            return base64.b64decode(result.stdout.strip()).decode('utf-8') if result.returncode == 0 else ''
        if sys.platform == 'win32':
            with open(_windows_file(account), 'rb') as f:
                return _dpapi(f.read(), protect=False).decode('utf-8')
    except Exception:
        pass
    return ''


def save(password, account=ACCOUNT):
    """Salva la password; una password vuota la rimuove."""
    if not password:
        return forget(account)
    try:
        if sys.platform == 'darwin':
            # In base64 (niente caratteri da proteggere) e passata sullo standard input, non tra gli argomenti
            # del comando, che sarebbero visibili agli altri programmi.
            encoded = base64.b64encode(password.encode('utf-8')).decode('ascii')
            command = f'add-generic-password -U -s {SERVICE} -a {account} -w {encoded}\n'
            subprocess.run(['security', '-i'], input=command, capture_output=True, text=True)
        elif sys.platform == 'win32':
            path = _windows_file(account)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'wb') as f:
                f.write(_dpapi(password.encode('utf-8'), protect=True))
    except Exception:
        pass


def forget(account=ACCOUNT):
    try:
        if sys.platform == 'darwin':
            subprocess.run(['security', 'delete-generic-password', '-s', SERVICE, '-a', account], capture_output=True)
        elif sys.platform == 'win32':
            os.remove(_windows_file(account))
    except Exception:
        pass


def load_conversations():
    """Conversazioni salvate, come coppie (id, nome), e id di quella aperta."""
    try:
        with open(_list_file(), encoding='utf-8') as f:
            data = json.load(f)
        return [(item['id'], item['name']) for item in data['conversations']], data['current']
    except (OSError, ValueError, KeyError, TypeError):
        # La vecchia password unica diventa la prima conversazione, senza spostarla da dov'è.
        return ([(ACCOUNT, 'Generale')] if load() else []), ACCOUNT


def save_conversations(items, current):
    path = _list_file()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + '.tmp', 'w', encoding='utf-8') as f:
            json.dump({'current': current, 'conversations': [{'id': key, 'name': name} for key, name in items]}, f)
        os.replace(path + '.tmp', path)  # un'interruzione a metà non perde l'elenco
    except OSError:
        pass


def _folder():
    base = '~/Library/Application Support' if sys.platform == 'darwin' else os.environ.get('APPDATA', '~')
    return os.path.join(os.path.expanduser(base), SERVICE)


def _list_file():
    return os.path.join(_folder(), 'conversations.json')


def _windows_file(account):
    return os.path.join(_folder(), f'{account}.bin')


def _dpapi(data, protect):
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [('cbData', wintypes.DWORD), ('pbData', ctypes.POINTER(ctypes.c_char))]

    buffer = ctypes.create_string_buffer(data, len(data))
    source = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
    target = Blob()
    function = ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData
    if not function(ctypes.byref(source), None, None, None, None, 0, ctypes.byref(target)):
        raise OSError('DPAPI non riuscita')
    try:
        return ctypes.string_at(target.pbData, target.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        ctypes.windll.kernel32.LocalFree(ctypes.cast(target.pbData, ctypes.c_void_p))

"""Verifica che ogni conversazione usi la propria password: `python3 -m unittest test_conversations.py`."""
import tempfile
import unittest
from unittest.mock import Mock, patch

import easycrypt
import password_store


class Var:
    """StringVar senza finestra."""
    def __init__(self, value=''):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class ConversationTests(unittest.TestCase):
    def setUp(self):
        self.saved = {}
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for name, value in dict(
                _folder=lambda: folder.name, load=lambda key='password': self.saved.get(key, ''),
                save=lambda password, key='password': self.saved.update({key: password}),
                forget=lambda key='password': self.saved.pop(key, None)).items():
            patcher = patch.object(password_store, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def app(self, *pairs):
        app = easycrypt.App.__new__(easycrypt.App)
        app.conversations = [dict(id=name.lower(), name=name, password=password) for name, password in pairs]
        app.current = app.conversations[0]
        app.name, app.password, app.remember = Var(app.current['name']), Var(app.current['password']), Var(True)
        for name in ('show_conversation', 'show_password_state', 'schedule', 'close_settings'):
            setattr(app, name, Mock())
        return app

    def test_old_password_becomes_first_conversation(self):
        self.assertEqual(password_store.load_conversations(), ([], 'password'))
        self.saved['password'] = 'vecchia'
        self.assertEqual(password_store.load_conversations(), ([('password', 'Generale')], 'password'))

    def test_list_survives_restart(self):
        password_store.save_conversations([('a', 'Marco'), ('b', 'Anna è qui')], 'b')
        self.assertEqual(password_store.load_conversations(), ([('a', 'Marco'), ('b', 'Anna è qui')], 'b'))

    def test_switching_keeps_each_password(self):
        app = self.app(('Marco', 'uno'), ('Anna', 'due'))
        app.open_conversation(app.conversations[1])
        self.assertEqual((app.name.get(), app.password.get()), ('Anna', 'due'))
        self.assertEqual([item['password'] for item in app.conversations], ['uno', 'due'])
        app.password.set('tre')
        app.password_changed()
        self.assertEqual([item['password'] for item in app.conversations], ['uno', 'tre'])
        self.assertEqual(self.saved, {'anna': 'tre'})

    def test_same_password_is_refused_without_touching_the_other(self):
        app = self.app(('Marco', 'uno'), ('Anna', 'due'))
        app.password.set('due')
        app.password_changed()
        self.assertIs(app.twin(), app.conversations[1])
        self.assertEqual([item['password'] for item in app.conversations], ['', 'due'])

    def test_encrypts_for_open_conversation_and_decrypts_with_any(self):
        app = self.app(('Marco', 'uno'), ('Anna', 'due'), ('Vuota', ''))
        names = lambda encrypt: [item['name'] for item in app.candidates(encrypt)]
        self.assertEqual(names(True), ['Marco'])
        self.assertEqual(names(False), ['Marco', 'Anna'])

    def test_removing_the_last_one_starts_over(self):
        app = self.app(('Marco', 'uno'))
        self.saved['marco'] = 'uno'
        with patch.object(easycrypt.tkinter.messagebox, 'askokcancel', return_value=False):
            app.remove_conversation()
        self.assertEqual(self.saved, {'marco': 'uno'})
        with patch.object(easycrypt.tkinter.messagebox, 'askokcancel', return_value=True):
            app.remove_conversation()
        self.assertEqual(self.saved, {})
        self.assertEqual([item['password'] for item in app.conversations], [''])


if __name__ == '__main__':
    unittest.main()

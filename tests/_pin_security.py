"""Тесты не трогают настоящую связку ключей: BRAIN_SECURITY указывает на заглушку, пока тест не подставит свою.

Импортируется первой строкой каждого тестового файла (discover -s tests кладёт эту папку в sys.path).
"""
import os

if not os.environ.get("BRAIN_SECURITY"):  # пустое значение secret_store тоже считает «не задано»
    os.environ["BRAIN_SECURITY"] = "/usr/bin/false"

import os
import uuid

from domain.rule_violation import RuleViolation

# допустимые расширения и начальные байты (сигнатуры) настоящих изображений
_SIGNATURES = {
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".gif": (b"GIF87a", b"GIF89a"),
    ".webp": (b"RIFF",),
}
URL_PREFIX = "/uploads/"


class PhotoStorage:
    """Хранилище фотографий лотов: загруженные файлы лежат в папке на диске, в лоте хранятся их адреса
    вида /uploads/<имя файла>. Принимаются только изображения (jpg, png, gif, webp) не больше max_size_mb."""

    def __init__(self, directory: str, max_size_mb: float = 5):
        self.directory = directory
        self.max_size_mb = max_size_mb
        os.makedirs(directory, exist_ok=True)

    def save(self, file) -> str:
        """Сохраняет загруженный файл (объект с атрибутами filename и stream/read) и возвращает его адрес."""
        extension = os.path.splitext(file.filename or "")[1].lower()
        if extension not in _SIGNATURES:
            raise RuleViolation(f"Файл «{file.filename}» не подходит: нужны изображения jpg, png, gif или webp")
        data = file.read(int(self.max_size_mb * 1024 * 1024) + 1)
        if len(data) > self.max_size_mb * 1024 * 1024:
            raise RuleViolation(f"Файл «{file.filename}» больше {self.max_size_mb:g} МБ")
        if not any(data.startswith(signature) for signature in _SIGNATURES[extension]):
            raise RuleViolation(f"Файл «{file.filename}» не является изображением")
        name = uuid.uuid4().hex + (".jpg" if extension == ".jpeg" else extension)
        with open(os.path.join(self.directory, name), "wb") as target:
            target.write(data)
        return URL_PREFIX + name

    def delete(self, url: str) -> None:
        """Удаляет файл по адресу (нужно, если лот не удалось создать после загрузки фото)."""
        if url.startswith(URL_PREFIX):
            path = os.path.join(self.directory, os.path.basename(url))
            if os.path.exists(path):
                os.remove(path)

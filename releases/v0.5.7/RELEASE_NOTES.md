# BioAtlasED v0.5.7 — Atlas and Expedition

**Windows x64:** распакуйте ZIP в новую папку и запустите `BioAtlasED.exe`. Python устанавливать не нужно. Перед обновлением сохраните копию своей базы в `%LOCALAPPDATA%\BioAtlas-Python\`.

- **Карта:** «Загрузить данные» при пустом кэше, «Обновить данные» после загрузки. У выбранной области видны радиус и расстояние от корабля до центра, если известна его позиция.
- **Экспедиция:** активная остановка отделена от просматриваемой системы. Кнопка в блоке маршрута копирует название активной остановки. Видны посещённые и пропущенные точки и длина пути между остановками.
- При отсутствии подходящих систем интерфейс подсказывает, что проверить. Переход на следующую остановку из этого блока доступен после подтверждённого прибытия.

Алгоритм маршрутов, формат профиля и настройки EDDN не изменились.

**English:** Atlas now separates initial download from refresh and shows the survey radius and, when available, ship-to-area distance. Expedition keeps the active stop separate from the inspected system, with a copy action, visited/skipped counts and route length between stops. The Windows ZIP is self-contained.

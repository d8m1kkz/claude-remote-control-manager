# rc-api.py: REST-сервер

Договор между `rc-api.py` и клиентами. REST-сервер управляет серверами через [API Clauster](https://schubydoo.github.io/clauster/latest/public-api/), поэтому список и состояние совпадают с панелью Clauster. Сведения о сессиях собирает [rc-info.py](rc-info.md). Термины описаны в [CONTEXT.md](CONTEXT.md).

## Адрес

REST-сервер слушает только `127.0.0.1:8080`. Снаружи доступ даёт Caddy: HTTPS и вход по имени и паролю.

## Запросы

| Запрос | Что делает | Ответ |
|---|---|---|
| `GET /rc` | веб-интерфейс | страница `rc.html` |
| `GET /servers` | состояние серверов всех папок | JSON, как `rc.sh status`, без `asking` |
| `POST /start?folder=ПАПКА` | запускает сервер папки | пусто |
| `POST /stop?folder=ПАПКА` | останавливает сервер папки | пусто |
| `GET /info?folder=ПАПКА` | сведения о сессиях | JSON, как `rc-info.py`; название сессии — начало первого сообщения человека |

Успех — код 200. Ошибка — код 400 и её текст. Неизвестный путь — код 404. `POST` из браузера со страницы другого сайта — код 403.

Имя папки кодируется как параметр URL.

## Clauster

Адрес `http://127.0.0.1:7621`. Токен лежит в `~/.clauster/rc-api.token` (права 600), в репозиторий он не попадает:

```
clauster api-token issue -c ~/.clauster/clauster.yml rc-api
```

Скрытые папки берутся из `rc.conf`. Перед запуском новая папка отмечается доверенной. Папка без git запускается с `spawn_mode: same-dir`, остальные параметры заданы в `clauster.yml`.

## Веб-интерфейс

`/rc`: список папок, запуск и остановка щелчком по имени, «Инфо» и «Остановить все».

## Служба

Репозиторий лежит в `/home/dima/projects/claude-remote-control-manager`:

```
sudo cp /home/dima/projects/claude-remote-control-manager/rc-api.service /etc/systemd/system/ && sudo systemctl daemon-reload && sudo systemctl enable --now rc-api
```

Перезапуск службы не останавливает серверы `claude`: ими управляет Clauster.

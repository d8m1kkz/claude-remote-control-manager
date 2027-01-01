# rc-api.py: REST-сервер

Договор между `rc-api.py` и клиентами. REST-сервер вызывает [rc.sh](rc.md) и [rc-info.py](rc-info.md), формат их вывода описан там. Термины описаны в [CONTEXT.md](CONTEXT.md).

## Адрес

REST-сервер слушает только `127.0.0.1:8080`. Снаружи доступ даёт Caddy: HTTPS и вход по имени и паролю.

## Запросы

| Запрос | Что делает | Ответ |
|---|---|---|
| `GET /rc` | веб-интерфейс | страница `rc.html` |
| `GET /servers` | состояние серверов всех папок | JSON, как `rc.sh status` |
| `POST /start?folder=ПАПКА` | запускает сервер папки | пусто |
| `POST /stop?folder=ПАПКА` | останавливает сервер папки | пусто |
| `GET /info?folder=ПАПКА` | сведения о сессиях | JSON, как `rc-info.py` |

Успех — код 200. Ошибка скрипта — код 400 и её текст. Неизвестный путь — код 404. `POST` из браузера со страницы другого сайта — код 403.

Имя папки кодируется как параметр URL.

## Веб-интерфейс

`/rc` повторяет клиент Windows: список папок, запуск и остановка щелчком по имени, «Инфо», «окно», само открывает окно сервера, который ждёт ответа. Вместо «Выход» — кнопка «Остановить все».

«окно» — это `ttyd` по адресу `/terminal/?arg=ПАПКА`, он выполняет `rc.sh attach ПАПКА`. Служба `rc-terminal.service`, слушает только `127.0.0.1:7681`. В окне работают клавиши tmux, поэтому из него можно открыть обычную оболочку.

## Служба

Установка на Ubuntu, репозиторий лежит в `/home/dima/projects/claude-remote-control-manager`:

```
sudo apt install -y ttyd
sudo systemctl disable --now ttyd
sudo cp /home/dima/projects/claude-remote-control-manager/rc-api.service /home/dima/projects/claude-remote-control-manager/rc-terminal.service /etc/systemd/system/
sudo systemctl enable --now rc-api rc-terminal
```

Перезапуск службы не останавливает серверы `claude`.

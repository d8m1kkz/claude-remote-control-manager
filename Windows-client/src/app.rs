use crate::{
    config::Config,
    error_dialog,
    icon::{self, IconPainter, Rgb},
    info_window, rc,
    rc::{Server, State},
    work_area, Panel, ServerRow, Tray,
};
use slint::winit_030::{winit, EventResult, WinitWindowAccessor};
use slint::{Color, ComponentHandle, ModelRc, PhysicalPosition, VecModel};
use std::{cell::{Cell, RefCell}, collections::HashSet, rc::Rc};

const TOOLTIP_LIMIT: usize = 127;
const RC_ERROR_CAPTION: &str = "rc.sh";
const DOT_RUNNING: (u8, u8, u8) = (50, 205, 50);
const DOT_STOPPED: (u8, u8, u8) = (128, 128, 128);
const DOT_FAILED: (u8, u8, u8) = (255, 0, 0);

pub struct App {
    config: Config,
    tray: Tray,
    panel: Panel,
    rows: Rc<VecModel<ServerRow>>,
    painter: IconPainter,
    servers: RefCell<Vec<Server>>,
    // Папки, окно которых уже открыто из-за вопроса
    opened: RefCell<HashSet<String>>,
    last_icon: Cell<Option<(Rgb, usize)>>,
}

// Панель закрывается, когда фокус уходит из неё
pub fn hide_on_focus_loss(panel: &Panel) {
    let weak = panel.as_weak();
    panel.window().on_winit_window_event(move |_, event| {
        if let winit::event::WindowEvent::Focused(false) = event {
            weak.unwrap().hide().unwrap();
        }
        EventResult::Propagate
    });
}

impl App {
    pub fn new(config: Config, panel: Panel) -> Rc<App> {
        let rows = Rc::new(VecModel::default());
        let app = Rc::new(App {
            config,
            tray: Tray::new().unwrap(),
            panel,
            rows: rows.clone(),
            painter: IconPainter::new(),
            servers: RefCell::new(Vec::new()),
            opened: RefCell::new(HashSet::new()),
            last_icon: Cell::new(None),
        });
        app.panel.set_servers(ModelRc::from(rows));
        app.connect_tray();
        app.connect_panel();
        app.tray.show().unwrap();
        app
    }

    fn connect_tray(self: &Rc<Self>) {
        let app = self.clone();
        self.tray.on_toggle_panel(move || app.toggle_panel());
        let app = self.clone();
        self.tray.on_quit(move || app.quit());
    }

    fn connect_panel(self: &Rc<Self>) {
        let app = self.clone();
        self.panel.on_toggle(move |name| app.toggle_server(&name));
        let app = self.clone();
        self.panel.on_open_window(move |name| {
            app.panel.hide().unwrap();
            rc::open_window(&app.config, &name);
        });
        let app = self.clone();
        self.panel.on_open_info(move |name| {
            app.panel.hide().unwrap();
            info_window::open(&app.config, &name);
        });
    }

    // Опрашивает rc.sh status, обновляет значок, подсказку и панель, открывает окна с вопросами
    pub fn refresh(&self) {
        let servers = match rc::status(&self.config) {
            Ok(servers) => servers,
            Err(message) => {
                self.set_icon(icon::GRAY, 0);
                self.set_tooltip(format!("Ошибка: {message}"));
                return;
            }
        };
        let running: Vec<&Server> = servers.iter().filter(|s| s.state.is_running()).collect();
        let failed = servers.iter().any(|s| s.state == State::Failed);
        let color = if failed {
            icon::RED
        } else if !running.is_empty() {
            icon::GREEN
        } else {
            icon::GRAY
        };
        self.set_icon(color, running.len());

        let mut tooltip = format!("Работает: {} из {}", running.len(), servers.len());
        for server in &running {
            tooltip += &format!("\n{}", server.name);
        }
        self.set_tooltip(tooltip);

        self.open_windows_for_questions(&servers);
        self.rows.set_vec(servers.iter().map(server_row).collect::<Vec<_>>());
        *self.servers.borrow_mut() = servers;
    }

    fn set_icon(&self, color: Rgb, count: usize) {
        if self.last_icon.get() != Some((color, count)) {
            self.last_icon.set(Some((color, count)));
            self.tray.set_tray_icon(self.painter.paint(color, count));
        }
    }

    // Подсказка в Windows ограничена по длине, лишнее обрезается
    fn set_tooltip(&self, text: String) {
        let text = if text.chars().count() > TOOLTIP_LIMIT {
            text.chars().take(TOOLTIP_LIMIT - 1).collect::<String>() + "…"
        } else {
            text
        };
        self.tray.set_tray_tooltip(text.into());
    }

    fn open_windows_for_questions(&self, servers: &[Server]) {
        let mut opened = self.opened.borrow_mut();
        for server in servers {
            if server.state == State::Asking {
                if opened.insert(server.name.clone()) {
                    rc::open_window(&self.config, &server.name);
                }
            } else {
                opened.remove(&server.name);
            }
        }
    }

    fn toggle_panel(&self) {
        if self.panel.window().is_visible() {
            self.panel.hide().unwrap();
            return;
        }
        self.refresh();
        self.panel.show().unwrap();
        let size = self.panel.window().size();
        let (right, bottom) = work_area::bottom_right_corner();
        self.panel.window().set_position(PhysicalPosition::new(
            right - size.width as i32,
            bottom - size.height as i32,
        ));
    }

    // Запускает остановленный сервер или останавливает работающий
    fn toggle_server(&self, name: &str) {
        self.panel.hide().unwrap();
        let running = self
            .servers
            .borrow()
            .iter()
            .any(|s| s.name == name && s.state.is_running());
        let result = if running {
            rc::stop(&self.config, name)
        } else {
            rc::start(&self.config, name)
        };
        if let Err(message) = result {
            error_dialog::show(RC_ERROR_CAPTION, &message);
        }
        self.refresh();
    }

    // Останавливает все серверы и закрывает программу
    fn quit(&self) {
        for server in self.servers.borrow().iter().filter(|s| s.state != State::Stopped) {
            let _ = rc::stop(&self.config, &server.name);
        }
        slint::quit_event_loop().unwrap();
    }
}

fn server_row(server: &Server) -> ServerRow {
    let (r, g, b) = match server.state {
        State::Running | State::Asking => DOT_RUNNING,
        State::Stopped => DOT_STOPPED,
        State::Failed => DOT_FAILED,
    };
    ServerRow {
        name: server.name.clone().into(),
        dot: Color::from_rgb_u8(r, g, b),
        has_window: server.state != State::Stopped,
        has_info: server.state.is_running(),
    }
}

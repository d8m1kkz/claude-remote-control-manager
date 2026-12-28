#![windows_subsystem = "windows"]

mod app;
mod config;
mod error_dialog;
mod icon;
mod info;
mod info_window;
mod rc;
mod work_area;
mod wsl;

use slint::{Timer, TimerMode};
use std::{cell::RefCell, net::TcpListener, rc::Rc, time::Duration};

slint::include_modules!();

// Порт, который занимает работающая копия программы; вторая копия при запуске сразу закрывается
const SINGLE_INSTANCE_PORT: u16 = 47831;

fn main() {
    let Ok(_instance) = TcpListener::bind(("127.0.0.1", SINGLE_INSTANCE_PORT)) else {
        return;
    };
    // Панель создаётся до цикла событий, значок после: в другом порядке Windows значок не показывает
    let panel = Panel::new().unwrap();
    app::hide_on_focus_loss(&panel);
    // Значок создаётся уже после запуска цикла событий, иначе Windows его не показывает
    let keep = Rc::new(RefCell::new(None));
    let started = keep.clone();
    let starter = Timer::default();
    let mut panel = Some(panel);
    starter.start(TimerMode::SingleShot, Duration::from_millis(100), move || {
        let config = config::load();
        let interval = Duration::from_secs(config.poll_interval_secs);
        let app = app::App::new(config, panel.take().unwrap());
        app.refresh();
        let timer = Timer::default();
        let polling_app = app.clone();
        timer.start(TimerMode::Repeated, interval, move || polling_app.refresh());
        *started.borrow_mut() = Some((app, timer));
    });

    slint::run_event_loop_until_quit().unwrap();
}

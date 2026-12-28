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
use std::{net::TcpListener, time::Duration};

slint::include_modules!();

// Порт, который занимает работающая копия программы; вторая копия при запуске сразу закрывается
const SINGLE_INSTANCE_PORT: u16 = 47831;

fn main() {
    let Ok(_instance) = TcpListener::bind(("127.0.0.1", SINGLE_INSTANCE_PORT)) else {
        return;
    };
    let config = config::load();
    let interval = Duration::from_secs(config.poll_interval_secs);
    let app = app::App::new(config);
    app.refresh();

    let timer = Timer::default();
    let polling_app = app.clone();
    timer.start(TimerMode::Repeated, interval, move || polling_app.refresh());

    slint::run_event_loop_until_quit().unwrap();
}

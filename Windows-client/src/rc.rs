use crate::{config::Config, wsl};
use serde::Deserialize;

const RC_SCRIPT: &str = "rc.sh";

#[derive(Deserialize, Clone, Copy, PartialEq)]
#[serde(rename_all = "lowercase")]
pub enum State {
    Running,
    Asking,
    Stopped,
    Failed,
}

impl State {
    pub fn is_running(self) -> bool {
        matches!(self, State::Running | State::Asking)
    }
}

#[derive(Deserialize, Clone)]
pub struct Server {
    pub name: String,
    pub state: State,
}

pub fn status(config: &Config) -> Result<Vec<Server>, String> {
    let output = wsl::run(config, RC_SCRIPT, &["status"])?;
    serde_json::from_str(&output).map_err(|e| e.to_string())
}

pub fn start(config: &Config, name: &str) -> Result<(), String> {
    wsl::run(config, RC_SCRIPT, &["start", name]).map(|_| ())
}

pub fn stop(config: &Config, name: &str) -> Result<(), String> {
    wsl::run(config, RC_SCRIPT, &["stop", name]).map(|_| ())
}

pub fn open_window(config: &Config, name: &str) {
    wsl::open_in_console(config, RC_SCRIPT, &["attach", name]);
}

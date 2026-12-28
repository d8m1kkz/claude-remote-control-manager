use crate::config::Config;
use std::os::windows::process::CommandExt;
use std::process::Command;

const CREATE_NO_WINDOW: u32 = 0x0800_0000;
const CREATE_NEW_CONSOLE: u32 = 0x0000_0010;

fn command(config: &Config, script: &str, args: &[&str]) -> Command {
    let mut command = Command::new("wsl.exe");
    command
        .args(["-d", &config.distro, "-e"])
        .arg(format!("{}/{}", config.scripts_dir, script))
        .args(args);
    command
}

// Запускает скрипт без окна; при коде выхода не 0 возвращает текст из stderr
pub fn run(config: &Config, script: &str, args: &[&str]) -> Result<String, String> {
    let output = command(config, script, args)
        .creation_flags(CREATE_NO_WINDOW)
        .output()
        .map_err(|e| e.to_string())?;
    if output.status.success() {
        Ok(String::from_utf8_lossy(&output.stdout).into_owned())
    } else {
        Err(String::from_utf8_lossy(&output.stderr).trim().to_string())
    }
}

// Запускает скрипт в отдельном окне консоли и не ждёт его завершения
pub fn open_in_console(config: &Config, script: &str, args: &[&str]) {
    command(config, script, args)
        .creation_flags(CREATE_NEW_CONSOLE)
        .spawn()
        .unwrap();
}

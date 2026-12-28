const UI_ENTRY: &str = "ui/app.slint";
const UI_STYLE: &str = "fluent";

fn main() {
    let config = slint_build::CompilerConfiguration::new().with_style(UI_STYLE.into());
    slint_build::compile_with_config(UI_ENTRY, config).unwrap();
}

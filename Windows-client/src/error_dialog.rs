use crate::ErrorDialog;
use slint::ComponentHandle;

// Показывает окно с текстом ошибки
pub fn show(caption: &str, message: &str) {
    let dialog = ErrorDialog::new().unwrap();
    dialog.set_caption(caption.into());
    dialog.set_message(message.into());
    let weak = dialog.as_weak();
    dialog.on_close(move || weak.unwrap().hide().unwrap());
    dialog.show().unwrap();
}

use crate::{config::Config, error_dialog, info, InfoRow, InfoWindow};
use serde_json::Value;
use slint::{ComponentHandle, ModelRc, VecModel};
use std::{cell::RefCell, collections::HashSet, rc::Rc};

const ERROR_CAPTION: &str = "rc-info.py";

// Данные одного открытого окна «Инфо»: последний ответ rc-info.py и раскрытые узлы
struct InfoView {
    config: Config,
    name: String,
    json: RefCell<Value>,
    expanded: RefCell<HashSet<String>>,
    rows: Rc<VecModel<InfoRow>>,
}

impl InfoView {
    fn reload(&self) -> Result<(), String> {
        *self.json.borrow_mut() = info::fetch(&self.config, &self.name)?;
        self.rebuild();
        Ok(())
    }

    fn toggle(&self, path: &str) {
        let mut expanded = self.expanded.borrow_mut();
        if !expanded.remove(path) {
            expanded.insert(path.to_string());
        }
        drop(expanded);
        self.rebuild();
    }

    fn rebuild(&self) {
        let rows = info::flatten(&self.json.borrow(), &self.expanded.borrow());
        self.rows.set_vec(
            rows.into_iter()
                .map(|row| InfoRow {
                    text: row.text.into(),
                    depth: row.depth as i32,
                    expandable: row.expandable,
                    expanded: row.expanded,
                    path: row.path.into(),
                })
                .collect::<Vec<_>>(),
        );
    }
}

// Открывает окно со сведениями о сессиях сервера папки; при ошибке показывает её текст
pub fn open(config: &Config, name: &str) {
    let view = Rc::new(InfoView {
        config: config.clone(),
        name: name.to_string(),
        json: RefCell::new(Value::Null),
        expanded: RefCell::new(HashSet::new()),
        rows: Rc::new(VecModel::default()),
    });
    if let Err(message) = view.reload() {
        error_dialog::show(ERROR_CAPTION, &message);
        return;
    }
    let window = InfoWindow::new().unwrap();
    window.set_folder(name.into());
    window.set_rows(ModelRc::from(view.rows.clone()));
    let refresh_view = view.clone();
    window.on_refresh(move || {
        if let Err(message) = refresh_view.reload() {
            error_dialog::show(ERROR_CAPTION, &message);
        }
    });
    window.on_toggle(move |path| view.toggle(&path));
    window.show().unwrap();
}

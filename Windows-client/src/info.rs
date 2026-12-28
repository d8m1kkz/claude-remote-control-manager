use crate::{config::Config, wsl};
use serde_json::Value;
use std::collections::HashSet;

const INFO_SCRIPT: &str = "rc-info.py";

// Одна видимая строка дерева
pub struct Row {
    pub text: String,
    pub depth: usize,
    pub expandable: bool,
    pub expanded: bool,
    pub path: String,
}

pub fn fetch(config: &Config, name: &str) -> Result<Value, String> {
    let output = wsl::run(config, INFO_SCRIPT, &[name])?;
    serde_json::from_str(&output).map_err(|e| e.to_string())
}

fn scalar_text(value: &Value) -> String {
    match value {
        Value::String(text) => text.clone(),
        other => other.to_string(),
    }
}

fn is_empty(value: &Value) -> bool {
    match value {
        Value::Object(map) => map.is_empty(),
        Value::Array(items) => items.is_empty(),
        _ => true,
    }
}

fn leaf(text: String, depth: usize) -> Row {
    Row { text, depth, expandable: false, expanded: false, path: String::new() }
}

// Добавляет строки дочерних узлов; содержимое узла видно, только если его путь раскрыт
fn push_children(
    value: &Value,
    parent_path: &str,
    depth: usize,
    expanded: &HashSet<String>,
    rows: &mut Vec<Row>,
) {
    match value {
        Value::Object(map) => {
            for (key, child) in map {
                if matches!(child, Value::Object(_) | Value::Array(_)) {
                    let path = format!("{parent_path}/{key}");
                    let is_expanded = expanded.contains(&path);
                    rows.push(Row {
                        text: key.clone(),
                        depth,
                        expandable: !is_empty(child),
                        expanded: is_expanded,
                        path: path.clone(),
                    });
                    if is_expanded {
                        push_children(child, &path, depth + 1, expanded, rows);
                    }
                } else {
                    rows.push(leaf(format!("{key}: {}", scalar_text(child)), depth));
                }
            }
        }
        Value::Array(items) => {
            for item in items {
                rows.push(leaf(scalar_text(item), depth));
            }
        }
        _ => {}
    }
}

// Превращает JSON из rc-info.py в плоский список видимых строк дерева
pub fn flatten(root: &Value, expanded: &HashSet<String>) -> Vec<Row> {
    let mut rows = Vec::new();
    push_children(root, "", 0, expanded, &mut rows);
    rows
}

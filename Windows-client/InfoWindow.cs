using System.Runtime.InteropServices;
using System.Text.Json;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;

namespace RcTray;

// Окно со сведениями о сессиях сервера: данные берутся при открытии и по кнопке "Обновить"
public class InfoWindow : Window
{
    const double InfoFontSize = 16; // 12 пунктов
    const double InfoWidth = 1200;  // ширина окна в пикселях экрана
    const double InfoHeight = 1400; // высота окна в пикселях экрана
    const string RefreshSymbol = "\u27F3";
    const string RefreshLabel = "Обновить";

    readonly TreeView tree = new();

    [DllImport("user32.dll")]
    static extern uint GetDpiForSystem();

    InfoWindow(string name)
    {
        var scale = GetDpiForSystem() / 96.0;
        Title = name;
        FontFamily = SystemFonts.IconFontFamily;
        FontSize = InfoFontSize;
        Width = InfoWidth / scale;
        Height = InfoHeight / scale;
        Left = SystemParameters.WorkArea.Right - Width;
        Top = SystemParameters.WorkArea.Top;

        var button = new Button
        {
            Content = RefreshSymbol,
            FontFamily = new FontFamily("Segoe UI Symbol"),
            FontSize = 18,
            Width = 36,
            Height = 36,
            ToolTip = RefreshLabel,
            Style = (Style)Application.Current.Resources["RefreshButton"],
            HorizontalAlignment = HorizontalAlignment.Right,
            VerticalAlignment = VerticalAlignment.Top
        };
        button.Click += (_, _) => Fill(name);
        Content = new Grid { Children = { tree, button } };
    }

    public static void Open(string name)
    {
        var window = new InfoWindow(name);
        if (window.Fill(name)) window.Show();
    }

    // Заполняет дерево свежими сведениями; при ошибке показывает её текст и возвращает false
    bool Fill(string name)
    {
        var result = Rc.Info(name);
        if (result.Code != 0)
        {
            MessageBox.Show(result.Err, "rc-info.py");
            return false;
        }
        var expanded = new HashSet<string>();
        CollectExpanded(tree.Items, "", expanded);
        tree.Items.Clear();
        using var json = JsonDocument.Parse(result.Out);
        AddNodes(tree.Items, json.RootElement);
        Expand(tree.Items, "", expanded);
        return true;
    }

    // Объект и список дают раскрывающуюся строку, значение пишется в той же строке
    static void AddNodes(ItemCollection items, JsonElement value)
    {
        foreach (var property in value.EnumerateObject())
        {
            var v = property.Value;
            if (v.ValueKind == JsonValueKind.Object)
            {
                var node = new TreeViewItem { Header = property.Name };
                AddNodes(node.Items, v);
                items.Add(node);
            }
            else if (v.ValueKind == JsonValueKind.Array)
            {
                var node = new TreeViewItem { Header = property.Name };
                foreach (var x in v.EnumerateArray())
                    node.Items.Add(new TreeViewItem { Header = x.ToString() });
                items.Add(node);
            }
            else
            {
                items.Add(new TreeViewItem { Header = $"{property.Name}: {v}" });
            }
        }
    }

    // Пути всех раскрытых узлов дерева
    static void CollectExpanded(ItemCollection items, string parent, HashSet<string> paths)
    {
        foreach (TreeViewItem node in items)
        {
            var path = parent + "\\" + node.Header;
            if (node.IsExpanded) paths.Add(path);
            CollectExpanded(node.Items, path, paths);
        }
    }

    // Раскрывает узлы, пути которых есть в списке
    static void Expand(ItemCollection items, string parent, HashSet<string> paths)
    {
        foreach (TreeViewItem node in items)
        {
            var path = parent + "\\" + node.Header;
            node.IsExpanded = paths.Contains(path);
            Expand(node.Items, path, paths);
        }
    }
}

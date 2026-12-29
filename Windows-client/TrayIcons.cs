using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.Runtime.InteropServices;

namespace RcTray;

// Значок в трее: цветной кружок с числом запущенных серверов (0 не пишется).
// Готовые значки запоминаются, чтобы не создавать их заново каждые 5 секунд.
public static class TrayIcons
{
    const int SmallIconWidth = 49; // SM_CXSMICON

    static readonly Dictionary<(Color, int), Icon> Cache = [];

    [DllImport("user32.dll")]
    static extern int GetSystemMetrics(int index);

    public static Icon Get(Color color, int count)
    {
        if (!Cache.TryGetValue((color, count), out var icon))
            Cache[(color, count)] = icon = Draw(color, count);
        return icon;
    }

    static Icon Draw(Color color, int count)
    {
        var size = GetSystemMetrics(SmallIconWidth);
        using var bitmap = new Bitmap(size, size);
        using var g = Graphics.FromImage(bitmap);
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;
        using var brush = new SolidBrush(color);
        g.FillEllipse(brush, 0, 0, size - 1, size - 1);
        if (count > 0)
        {
            var text = count.ToString();
            var fontSize = size * (text.Length > 1 ? 0.45f : 0.6f);
            using var font = new Font("Segoe UI", fontSize, FontStyle.Bold, GraphicsUnit.Pixel);
            using var format = new StringFormat
            {
                Alignment = StringAlignment.Center,
                LineAlignment = StringAlignment.Center
            };
            g.DrawString(text, font, Brushes.White, new RectangleF(0, 0, size, size), format);
        }
        return Icon.FromHandle(bitmap.GetHicon());
    }
}

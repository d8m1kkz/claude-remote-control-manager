use ab_glyph::{point, Font, FontVec, PxScale, ScaleFont};
use slint::{Image, Rgba8Pixel, SharedPixelBuffer};
use std::fs;

const SIZE: u32 = 32;
const FONT_PATH: &str = r"C:\Windows\Fonts\segoeuib.ttf";
const ONE_DIGIT_SCALE: f32 = 0.7;
const MANY_DIGITS_SCALE: f32 = 0.5;

pub type Rgb = [u8; 3];
pub const GRAY: Rgb = [128, 128, 128];
pub const GREEN: Rgb = [50, 205, 50];
pub const RED: Rgb = [255, 0, 0];

// Рисует значок для трея: цветной кружок с числом запущенных серверов (0 не пишется)
pub struct IconPainter {
    font: FontVec,
}

impl IconPainter {
    pub fn new() -> Self {
        Self { font: FontVec::try_from_vec(fs::read(FONT_PATH).unwrap()).unwrap() }
    }

    pub fn paint(&self, color: Rgb, count: usize) -> Image {
        let mut buffer = SharedPixelBuffer::<Rgba8Pixel>::new(SIZE, SIZE);
        let pixels = buffer.make_mut_slice();
        draw_circle(pixels, color);
        if count > 0 {
            self.draw_number(pixels, count);
        }
        Image::from_rgba8(buffer)
    }

    fn draw_number(&self, pixels: &mut [Rgba8Pixel], count: usize) {
        let text = count.to_string();
        let factor = if text.len() > 1 { MANY_DIGITS_SCALE } else { ONE_DIGIT_SCALE };
        let font = self.font.as_scaled(PxScale::from(SIZE as f32 * factor));
        let width: f32 = text.chars().map(|c| font.h_advance(font.glyph_id(c))).sum();
        let baseline = (SIZE as f32 + font.ascent() + font.descent()) / 2.0;
        let mut x = (SIZE as f32 - width) / 2.0;
        for c in text.chars() {
            let mut glyph = font.scaled_glyph(c);
            glyph.position = point(x, baseline);
            x += font.h_advance(glyph.id);
            if let Some(outline) = self.font.outline_glyph(glyph) {
                let bounds = outline.px_bounds();
                outline.draw(|gx, gy, coverage| {
                    let px = bounds.min.x as i32 + gx as i32;
                    let py = bounds.min.y as i32 + gy as i32;
                    if let Some(pixel) = pixels.get_mut((py as u32 * SIZE + px as u32) as usize) {
                        blend_white(pixel, coverage);
                    }
                });
            }
        }
    }
}

fn draw_circle(pixels: &mut [Rgba8Pixel], color: Rgb) {
    let center = SIZE as f32 / 2.0;
    let radius = center - 1.0;
    for y in 0..SIZE {
        for x in 0..SIZE {
            let dx = x as f32 + 0.5 - center;
            let dy = y as f32 + 0.5 - center;
            let alpha = (radius + 0.5 - (dx * dx + dy * dy).sqrt()).clamp(0.0, 1.0);
            pixels[(y * SIZE + x) as usize] =
                Rgba8Pixel { r: color[0], g: color[1], b: color[2], a: (alpha * 255.0) as u8 };
        }
    }
}

fn blend_white(pixel: &mut Rgba8Pixel, coverage: f32) {
    let mix = |channel: u8| (channel as f32 + (255.0 - channel as f32) * coverage) as u8;
    pixel.r = mix(pixel.r);
    pixel.g = mix(pixel.g);
    pixel.b = mix(pixel.b);
}

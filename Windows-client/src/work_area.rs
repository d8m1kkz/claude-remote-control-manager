use std::ffi::c_void;
use windows_sys::Win32::Foundation::RECT;
use windows_sys::Win32::UI::WindowsAndMessaging::{SystemParametersInfoW, SPI_GETWORKAREA};

// Правый нижний угол рабочей области экрана (без панели задач) в физических пикселях
pub fn bottom_right_corner() -> (i32, i32) {
    let mut area = RECT { left: 0, top: 0, right: 0, bottom: 0 };
    unsafe {
        SystemParametersInfoW(SPI_GETWORKAREA, 0, &mut area as *mut RECT as *mut c_void, 0);
    }
    (area.right, area.bottom)
}

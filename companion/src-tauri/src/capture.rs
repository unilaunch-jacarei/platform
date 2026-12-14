use std::io::Cursor;

use image::codecs::jpeg::JpegEncoder;
use image::imageops::FilterType;
use image::{DynamicImage, RgbaImage};
use xcap::Monitor;

use crate::error::CommandError;

const MAX_CAPTURE_WIDTH: u32 = 1280;
const JPEG_QUALITY: u8 = 72;

#[derive(Debug)]
pub struct CapturedScreen {
    pub jpeg: Vec<u8>,
    pub monitor_label: String,
}

#[cfg(target_os = "macos")]
mod macos_permission {
    #[link(name = "CoreGraphics", kind = "framework")]
    extern "C" {
        fn CGPreflightScreenCaptureAccess() -> bool;
        fn CGRequestScreenCaptureAccess() -> bool;
    }

    pub fn preflight() -> bool {
        unsafe { CGPreflightScreenCaptureAccess() }
    }

    pub fn request() -> bool {
        unsafe { CGRequestScreenCaptureAccess() }
    }
}

/// Garante a permissão de captura no sistema operacional antes de capturar.
///
/// No macOS a permissão precisa ser solicitada explicitamente; no Windows não há
/// permissão e no Linux o portal do Wayland ou o X11 cuidam da autorização.
pub fn request_screen_permission() -> Result<(), CommandError> {
    #[cfg(target_os = "macos")]
    {
        if macos_permission::preflight() || macos_permission::request() {
            return Ok(());
        }
        return Err(CommandError::new(
            "Permita o Companion em Ajustes do Sistema > Privacidade e Segurança > Gravação de Tela e tente novamente. Se necessário, reabra o Companion.",
            "capture_permission_denied",
        ));
    }

    #[cfg(not(target_os = "macos"))]
    {
        Ok(())
    }
}

/// Captura o monitor principal, reduz para no máximo 1280px e comprime em JPEG.
///
/// A redução é intencional: diminui o tráfego, o custo de armazenamento e a
/// exposição de detalhes irrelevantes da tela.
pub fn capture_primary_screen() -> Result<CapturedScreen, CommandError> {
    #[cfg(target_os = "macos")]
    {
        if !macos_permission::preflight() {
            return Err(CommandError::new(
                "Não foi possível capturar a tela. Autorize o Companion em Ajustes do Sistema > Privacidade e Segurança > Gravação de Tela e reabra o aplicativo.",
                "capture_permission_denied",
            ));
        }
    }

    let monitors = Monitor::all().map_err(|_| {
        CommandError::new(
            "Não foi possível acessar os monitores. Verifique a permissão de captura de tela.",
            "capture_unavailable",
        )
    })?;

    let monitor = monitors
        .iter()
        .find(|monitor| monitor.is_primary().unwrap_or(false))
        .or_else(|| monitors.first())
        .ok_or_else(|| {
            CommandError::new(
                "Nenhum monitor disponível para captura.",
                "capture_unavailable",
            )
        })?;

    let monitor_label = monitor
        .friendly_name()
        .unwrap_or_else(|_| "Tela principal".to_string());
    let image = monitor.capture_image().map_err(|_| {
        CommandError::new(
            "Não foi possível capturar a tela. Verifique as permissões do sistema.",
            "capture_failed",
        )
    })?;

    let (jpeg, _, _) = encode_jpeg(image, MAX_CAPTURE_WIDTH, JPEG_QUALITY)?;
    Ok(CapturedScreen {
        jpeg,
        monitor_label,
    })
}

fn encode_jpeg(
    image: RgbaImage,
    max_width: u32,
    quality: u8,
) -> Result<(Vec<u8>, u32, u32), CommandError> {
    let (width, height) = image.dimensions();
    if width == 0 || height == 0 {
        return Err(CommandError::new(
            "Captura de tela vazia.",
            "capture_failed",
        ));
    }

    let resized = if width > max_width {
        let scaled_height = ((height as f32) * (max_width as f32 / width as f32)).round() as u32;
        image::imageops::resize(
            &image,
            max_width,
            scaled_height.max(1),
            FilterType::Triangle,
        )
    } else {
        image
    };

    let (final_width, final_height) = resized.dimensions();
    let rgb = DynamicImage::ImageRgba8(resized).to_rgb8();
    let mut jpeg = Vec::new();
    let mut encoder = JpegEncoder::new_with_quality(Cursor::new(&mut jpeg), quality);
    encoder
        .encode(
            rgb.as_raw(),
            final_width,
            final_height,
            image::ExtendedColorType::Rgb8,
        )
        .map_err(|_| {
            CommandError::new("Não foi possível codificar a captura.", "capture_failed")
        })?;

    Ok((jpeg, final_width, final_height))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn encodes_and_resizes_screenshot() {
        let image = RgbaImage::from_pixel(4, 2, image::Rgba([90, 40, 200, 255]));
        let (jpeg, width, height) = encode_jpeg(image, 2, 72).unwrap();

        assert!(jpeg.starts_with(&[0xFF, 0xD8]));
        assert_eq!((width, height), (2, 1));
    }

    #[test]
    fn keeps_small_images_untouched() {
        let image = RgbaImage::from_pixel(2, 2, image::Rgba([0, 0, 0, 255]));
        let (jpeg, width, height) = encode_jpeg(image, 1280, 72).unwrap();
        assert_eq!((width, height), (2, 2));
        assert!(!jpeg.is_empty());
    }

    #[test]
    fn rejects_empty_images() {
        let image = RgbaImage::new(0, 0);
        assert!(encode_jpeg(image, 1280, 72).is_err());
    }
}

#[cfg(test)]
mod manual_tests {
    use super::*;

    #[test]
    #[ignore = "requer sessão gráfica e permissão de captura de tela"]
    fn captures_primary_screen() {
        let captured = capture_primary_screen().expect("captura de tela");
        assert!(captured.jpeg.starts_with(&[0xFF, 0xD8]));
    }
}

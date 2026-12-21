// Step 0.5.5: decode calibration photos with the EXIF/HEIF orientation applied (Apple ImageIO, the decoder
// macOS Photos and Preview use). Pixels keep the photo's own colour profile (Display P3 for the HEIC files,
// sRGB for the black JPGs): NO colour conversion is done here (whether to convert is an open question, see
// PROTOCOL.md). Used for the grouping/split (greyscale) and the volume labelling pack (JPEG).
//
// usage: swift decode_photos.swift <max_long_side or 0 for full size> <png|jpeg> <out_dir> <photo> [<photo> ...]
// output name: <parent folder>__<file stem>.<ext>
import Foundation
import ImageIO
import UniformTypeIdentifiers

let args = CommandLine.arguments
let maxSide = Int(args[1])!
let fmt = args[2]
let outDir = URL(fileURLWithPath: args[3])
for p in args.dropFirst(4) {
    let u = URL(fileURLWithPath: p)
    guard let src = CGImageSourceCreateWithURL(u as CFURL, nil),
          let props = CGImageSourceCopyPropertiesAtIndex(src, 0, nil) as? [String: Any] else {
        print("ERR read \(p)"); continue
    }
    let w = props[kCGImagePropertyPixelWidth as String] as! Int
    let h = props[kCGImagePropertyPixelHeight as String] as! Int
    let full = max(w, h)
    let opts: [CFString: Any] = [
        kCGImageSourceCreateThumbnailFromImageAlways: true,
        kCGImageSourceCreateThumbnailWithTransform: true,   // applies the orientation
        kCGImageSourceThumbnailMaxPixelSize: maxSide > 0 ? min(maxSide, full) : full,
        kCGImageSourceShouldCacheImmediately: true,
    ]
    guard let img = CGImageSourceCreateThumbnailAtIndex(src, 0, opts as CFDictionary) else {
        print("ERR decode \(p)"); continue
    }
    let stem = u.deletingPathExtension().lastPathComponent
    let folder = u.deletingLastPathComponent().lastPathComponent
    let ext = fmt == "png" ? "png" : "jpg"
    let out = outDir.appendingPathComponent("\(folder)__\(stem).\(ext)")
    let type = (fmt == "png" ? UTType.png : UTType.jpeg).identifier as CFString
    guard let dst = CGImageDestinationCreateWithURL(out as CFURL, type, 1, nil) else { print("ERR dest \(p)"); continue }
    var dprops: [CFString: Any] = [:]
    if fmt != "png" { dprops[kCGImageDestinationLossyCompressionQuality] = 0.95 }
    CGImageDestinationAddImage(dst, img, dprops as CFDictionary)   // no orientation tag written: pixels are upright
    if !CGImageDestinationFinalize(dst) { print("ERR write \(p)"); continue }
    print("\(p)|\(w)x\(h)|\(img.width)x\(img.height)|\(out.path)")
}

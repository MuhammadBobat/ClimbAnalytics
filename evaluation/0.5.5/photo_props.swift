// Step 0.5.5: print one line per photo: path|EXIF orientation|stored WxH|colour profile|DateTimeOriginal|camera model
// (Apple ImageIO). usage: swift photo_props.swift <photo> [<photo> ...]
import Foundation
import ImageIO
for p in CommandLine.arguments.dropFirst() {
  let u = URL(fileURLWithPath: p)
  guard let s = CGImageSourceCreateWithURL(u as CFURL, nil),
        let pr = CGImageSourceCopyPropertiesAtIndex(s, 0, nil) as? [String: Any] else { print("\(p)|ERR"); continue }
  let o = pr[kCGImagePropertyOrientation as String] ?? "none"
  let w = pr[kCGImagePropertyPixelWidth as String] ?? "?"
  let h = pr[kCGImagePropertyPixelHeight as String] ?? "?"
  let prof = pr[kCGImagePropertyProfileName as String] ?? "?"
  let exif = pr[kCGImagePropertyExifDictionary as String] as? [String: Any]
  let dt = exif?[kCGImagePropertyExifDateTimeOriginal as String] ?? "none"
  let tiff = pr[kCGImagePropertyTIFFDictionary as String] as? [String: Any]
  let model = tiff?[kCGImagePropertyTIFFModel as String] ?? "none"
  print("\(p)|\(o)|\(w)x\(h)|\(prof)|\(dt)|\(model)")
}

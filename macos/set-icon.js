// Finder stores its custom icon separately from the app bundle's normal Dock icon.
ObjC.import("AppKit");
function run(args) {
    const icon = $.NSImage.alloc.initWithContentsOfFile(args[1]);
    if (!$.NSWorkspace.sharedWorkspace.setIconForFileOptions(icon, args[0], 0)) {
        throw Error("Could not set the custom Finder icon");
    }
}

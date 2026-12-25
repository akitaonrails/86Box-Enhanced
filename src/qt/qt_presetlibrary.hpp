/*
 * 86Box    A hypervisor and IBM PC system emulator that specializes in
 *          running old operating systems and software designed for IBM
 *          PC systems and compatibles from 1981 through fairly recent
 *          system designs based on the PCI bus.
 *
 *          This file is part of the 86Box distribution.
 *
 *          Preset library for the VM Manager wizard: where pre-installed
 *          hard disk images ("masters") and install media live, copying a
 *          master into a new machine, and importing downloaded archives.
 *
 *          Layout under the library folder:
 *            images/hdd/<preset>/<os>/   86box.cfg, disk.img, nvr/ (a master)
 *            media/<os>/                 disk images and CD images
 *            downloads/<os>/             archives as downloaded (WinWorld etc.)
 *
 * Authors: AkitaOnRails
 *
 *          Copyright 2026 AkitaOnRails
 */
#ifndef QT_PRESETLIBRARY_HPP
#define QT_PRESETLIBRARY_HPP

#include <QString>
#include <QStringList>

class PresetLibrary {
public:
    explicit PresetLibrary(const QString &root = QString());

    // $INFINITEPC_ROOT if set, else <portable dir>/library in portable mode, else
    // <data dir>/86Box/library (~/.local/share on Linux, %LOCALAPPDATA% on Windows).
    static QString defaultRoot();
    // Portable mode (86box_global.cfg next to the executable) keeps the library there too.
    static void setPortableDir(const QString &dir);
    const QString &root() const { return root_; }

    // The master for a preset and OS, or "" if there is none (86box.cfg and disk.img present).
    QString masterDir(const QString &preset, const QString &os) const;
    QString mediaDir(const QString &os) const;
    QString downloadsDir(const QString &os) const;

    // Copy a master into an empty folder: the disk (sparse), the CMOS (nvr/) and the
    // configuration. The master itself is never written to. Returns false and sets error on failure.
    static bool copyMaster(const QString &masterDir, const QString &destDir, QString *error);
    // A master's 86box.cfg for a new machine: without its uuid and the media it was built with.
    static QString machineConfig(const QString &masterConfig);
    // Copy the files of an nvr folder into destDir/nvr, writable. A missing folder is not an error.
    static bool copyNvr(const QString &fromDir, const QString &destDir, QString *error);
    // The CMOS (and flash settings) shipped for a preset with a blank disk of diskMb, the BIOS
    // set up so the first boot doesn't stop for setup: a resource folder, which may not exist.
    static QString presetCmosDir(const QString &preset, int diskMb);
    // Copy a file without writing its runs of zero blocks, so disk images stay sparse.
    static bool copySparse(const QString &from, const QString &to, QString *error);

    static bool isFloppyImage(const QString &path);
    static bool isCdImage(const QString &path);
    static bool isArchive(const QString &path);

    struct Found {
        QStringList floppies; // in disk order
        QStringList cds;
    };
    // Disk images under the OS's media folder (and its sub-folders).
    Found findMedia(const QString &os) const;
    static Found findMediaIn(const QString &dir);

    // Extract the disk and CD images from an archive into destDir. Returns how many were
    // extracted, or -1 and sets error.
    static int importArchive(const QString &archive, const QString &destDir, QString *error);

    // The floppies to install from in a drive of driveType ("35_2hd", ...; "" for any): of sets
    // kept in sub-folders (FreeDOS has 1.2 MB, 1.44 MB and 720 KB ones) the one with the largest
    // disks the drive takes, then the boot disk first (a name with "install" or "boot" in it,
    // as OS/2's Install.img or NeXTSTEP's Boot_Disk) and the rest in disk order.
    static QStringList installSet(const QStringList &floppies, const QString &driveType);

    // Write an .m3u playlist of floppies (relative to its folder) so the floppy menu can step
    // through the set. Returns the playlist path, or "" on failure.
    static QString writePlaylist(const QStringList &floppies, const QString &path);

private:
    QString root_;
};

#endif

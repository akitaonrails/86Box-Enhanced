/*
 * 86Box    A hypervisor and IBM PC system emulator that specializes in
 *          running old operating systems and software designed for IBM
 *          PC systems and compatibles from 1981 through fairly recent
 *          system designs based on the PCI bus.
 *
 *          This file is part of the 86Box distribution.
 *
 *          Downloads the ROM set this build was tested with (a pinned
 *          archive of github.com/86Box/roms), checks its SHA-256 and
 *          unpacks it into the user's ROM folder.
 *
 * Authors: AkitaOnRails
 *
 *          Copyright 2026 AkitaOnRails
 */
#ifndef QT_ROMDOWNLOADER_HPP
#define QT_ROMDOWNLOADER_HPP

#include <QCryptographicHash>
#include <QFile>
#include <QObject>
#include <QPointer>
#include <QUrl>

class QNetworkAccessManager;
class QNetworkReply;

class RomDownloader : public QObject {
    Q_OBJECT

public:
    RomDownloader(const QUrl &url, const QString &sha256, const QString &version, QObject *parent = nullptr);
    ~RomDownloader() override;

    // <data dir>/86Box/roms: one of the folders 86Box searches (plat_init_rom_paths()). In
    // portable mode, <portable dir>/roms, which 86Box searches as the executable's roms folder.
    static QString userRomDir();
    static void    setPortableDir(const QString &dir);
    // The version recorded by the last download into dir, or "".
    static QString installedVersion(const QString &dir);

    void start();
    void cancel();
    bool isFinished() const { return finished_; }

    // Unpack a .tar.gz of the roms repository into dest, dropping its top folder. Files that are
    // already there are replaced. Returns the number of files written, or -1 and sets error.
    static int unpack(const QString &archive, const QString &dest, QString *error);

signals:
    void progress(qint64 received, qint64 total);
    void finished(bool ok, const QString &message);

private slots:
    void finish(bool ok, const QString &message);
    void readyRead();
    void downloadFinished();

private:
    QUrl                   url_;
    QString                sha256_;
    QString                version_;
    QNetworkAccessManager *net_ = nullptr;
    QPointer<QNetworkReply> reply_;
    QFile                  file_;
    QCryptographicHash     hash_ { QCryptographicHash::Sha256 };
    bool                   finished_ = false;
};

#endif

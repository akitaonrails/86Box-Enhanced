/*
 * 86Box    A hypervisor and IBM PC system emulator that specializes in
 *          running old operating systems and software designed for IBM
 *          PC systems and compatibles from 1981 through fairly recent
 *          system designs based on the PCI bus.
 *
 *          This file is part of the 86Box distribution.
 *
 *          ROM set downloader for the VM Manager wizard.
 *
 * Authors: AkitaOnRails
 *
 *          Copyright 2026 AkitaOnRails
 */
#include "qt_romdownloader.hpp"

#include <QDir>
#include <QFileInfo>
#include <QNetworkAccessManager>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QSaveFile>
#include <QStandardPaths>

#include <archive.h>
#include <archive_entry.h>

static const char *marker = ".86box-roms-version";

RomDownloader::RomDownloader(const QUrl &url, const QString &sha256, const QString &version, QObject *parent)
    : QObject(parent)
    , url_(url)
    , sha256_(sha256.toLower())
    , version_(version)
{
}

RomDownloader::~RomDownloader()
{
    cancel();
}

static QString &
portableDir()
{
    static QString dir;
    return dir;
}

void
RomDownloader::setPortableDir(const QString &dir)
{
    portableDir() = dir;
}

QString
RomDownloader::userRomDir()
{
    if (!portableDir().isEmpty())
        return QDir(portableDir()).filePath(QStringLiteral("roms"));
    return QDir(QStandardPaths::writableLocation(QStandardPaths::GenericDataLocation)).filePath(QStringLiteral("86Box/roms"));
}

QString
RomDownloader::installedVersion(const QString &dir)
{
    QFile f(QDir(dir).filePath(QString::fromLatin1(marker)));
    if (!f.open(QIODevice::ReadOnly))
        return {};
    return QString::fromUtf8(f.readAll()).trimmed();
}

void
RomDownloader::start()
{
    const QDir tmp(QStandardPaths::writableLocation(QStandardPaths::TempLocation));
    file_.setFileName(tmp.filePath(QStringLiteral("86box-roms-%1.tar.gz").arg(sha256_.left(12))));
    if (!file_.open(QIODevice::WriteOnly | QIODevice::Truncate)) {
        finish(false, tr("Can't write %1").arg(file_.fileName()));
        return;
    }
    hash_.reset();
    finished_ = false;
    if (!net_)
        net_ = new QNetworkAccessManager(this);
    QNetworkRequest req(url_);
    req.setAttribute(QNetworkRequest::RedirectPolicyAttribute, QNetworkRequest::NoLessSafeRedirectPolicy);
    req.setHeader(QNetworkRequest::UserAgentHeader, QStringLiteral("86Box-VMManager"));
    reply_ = net_->get(req);
    connect(reply_, &QNetworkReply::readyRead, this, &RomDownloader::readyRead);
    connect(reply_, &QNetworkReply::downloadProgress, this, &RomDownloader::progress);
    connect(reply_, &QNetworkReply::finished, this, &RomDownloader::downloadFinished);
}

void
RomDownloader::cancel()
{
    if (reply_) {
        disconnect(reply_, nullptr, this, nullptr);
        reply_->abort();
        reply_->deleteLater();
    }
    if (file_.isOpen()) {
        file_.close();
        file_.remove();
    }
}

void
RomDownloader::finish(bool ok, const QString &message)
{
    finished_ = true;
    emit finished(ok, message);
}

void
RomDownloader::readyRead()
{
    const auto data = reply_->readAll();
    hash_.addData(data);
    file_.write(data);
}

void
RomDownloader::downloadFinished()
{
    readyRead();
    file_.close();
    const auto err = reply_->error();
    const auto msg = reply_->errorString();
    reply_->deleteLater();
    if (err != QNetworkReply::NoError) {
        file_.remove();
        finish(false, tr("The download failed: %1").arg(msg));
        return;
    }
    const auto got = QString::fromLatin1(hash_.result().toHex());
    if (!sha256_.isEmpty() && got != sha256_) {
        file_.remove();
        finish(false, tr("The downloaded file doesn't match the expected checksum (got %1).").arg(got));
        return;
    }
    QString    error;
    const auto dest = userRomDir();
    const int  n    = unpack(file_.fileName(), dest, &error);
    file_.remove();
    if (n < 0) {
        finish(false, error);
        return;
    }
    QSaveFile m(QDir(dest).filePath(QString::fromLatin1(marker)));
    if (m.open(QIODevice::WriteOnly)) {
        m.write(version_.toUtf8());
        m.commit();
    }
    finish(true, tr("Installed %n ROM file(s) in %1.", nullptr, n).arg(QDir::toNativeSeparators(dest)));
}

int
RomDownloader::unpack(const QString &archivePath, const QString &dest, QString *error)
{
    struct archive *a = archive_read_new();
    archive_read_support_filter_all(a);
    archive_read_support_format_all(a);
    if (archive_read_open_filename(a, QFile::encodeName(archivePath).constData(), 64 * 1024) != ARCHIVE_OK) {
        if (error)
            *error = tr("Can't open %1: %2").arg(archivePath, QString::fromUtf8(archive_error_string(a)));
        archive_read_free(a);
        return -1;
    }
    const QDir            root(dest);
    int                   count = 0;
    int                   r;
    struct archive_entry *entry;
    while ((r = archive_read_next_header(a, &entry)) == ARCHIVE_OK) {
        if (archive_entry_filetype(entry) != AE_IFREG)
            continue;
        // "roms-<commit>/machines/..." -> "machines/...". Refuse anything that would leave dest.
        auto       inner = QString::fromUtf8(archive_entry_pathname(entry));
        const auto slash = inner.indexOf(QLatin1Char('/'));
        if (slash < 0)
            continue;
        inner            = QDir::cleanPath(inner.mid(slash + 1));
        if (inner.isEmpty() || inner.startsWith(QLatin1String("..")) || QDir::isAbsolutePath(inner))
            continue;
        const auto path = root.filePath(inner);
        root.mkpath(QFileInfo(inner).path());
        QFile out(path);
        if (!out.open(QIODevice::WriteOnly | QIODevice::Truncate)) {
            if (error)
                *error = tr("Can't write %1").arg(path);
            archive_read_free(a);
            return -1;
        }
        const void *buf;
        size_t      size;
        la_int64_t  offset;
        while ((r = archive_read_data_block(a, &buf, &size, &offset)) == ARCHIVE_OK) {
            if (!out.seek(offset) || out.write(static_cast<const char *>(buf), static_cast<qint64>(size)) != static_cast<qint64>(size)) {
                if (error)
                    *error = tr("Can't write %1").arg(path);
                archive_read_free(a);
                return -1;
            }
        }
        if (r != ARCHIVE_EOF) {
            if (error)
                *error = tr("Can't unpack %1: %2").arg(inner, QString::fromUtf8(archive_error_string(a)));
            archive_read_free(a);
            return -1;
        }
        count++;
    }
    const bool ok = r == ARCHIVE_EOF;
    if (!ok && error)
        *error = tr("Can't read %1: %2").arg(archivePath, QString::fromUtf8(archive_error_string(a)));
    archive_read_free(a);
    return ok ? count : -1;
}

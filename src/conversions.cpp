#include "conversions.h"

#include <cstddef>
#include <cstdio>

#include <spdlog/spdlog.h>

#include "logger_manager.h"

namespace video2x {
namespace conversions {

struct CachedSwsContext {
    SwsContext* ctx = nullptr;
    ~CachedSwsContext() {
        if (ctx) {
            sws_freeContext(ctx);
            ctx = nullptr;
        }
    }
};

thread_local CachedSwsContext tl_convert_sws_ctx;
thread_local CachedSwsContext tl_mat_sws_ctx;

// Convert AVFrame format
[[gnu::target_clones("arch=x86-64-v4", "arch=x86-64-v3", "default")]]
AVFrame* convert_avframe_pix_fmt(AVFrame* src_frame, AVPixelFormat pix_fmt) {
    if (src_frame->format == pix_fmt) {
        return av_frame_clone(src_frame);
    }

    AVFrame* dst_frame = av_frame_alloc();
    if (dst_frame == nullptr) {
        logger()->error("Failed to allocate destination AVFrame.");
        return nullptr;
    }

    dst_frame->format = pix_fmt;
    dst_frame->width = src_frame->width;
    dst_frame->height = src_frame->height;

    // Allocate memory for the converted frame
    if (av_frame_get_buffer(dst_frame, 32) < 0) {
        logger()->error("Failed to allocate memory for AVFrame.");
        av_frame_free(&dst_frame);
        return nullptr;
    }

    // Reuse cached SwsContext for pixel format conversion
    tl_convert_sws_ctx.ctx = sws_getCachedContext(
        tl_convert_sws_ctx.ctx,
        src_frame->width,
        src_frame->height,
        static_cast<AVPixelFormat>(src_frame->format),
        dst_frame->width,
        dst_frame->height,
        pix_fmt,
        SWS_FAST_BILINEAR,
        nullptr,
        nullptr,
        nullptr
    );

    if (tl_convert_sws_ctx.ctx == nullptr) {
        logger()->error("Failed to initialize swscale context.");
        av_frame_free(&dst_frame);
        return nullptr;
    }

    // Perform the conversion
    sws_scale(
        tl_convert_sws_ctx.ctx,
        src_frame->data,
        src_frame->linesize,
        0,
        src_frame->height,
        dst_frame->data,
        dst_frame->linesize
    );

    return dst_frame;
}

// Convert AVFrame to ncnn::Mat by copying the data
[[gnu::target_clones("arch=x86-64-v4", "arch=x86-64-v3", "default")]]
ncnn::Mat avframe_to_ncnn_mat(AVFrame* frame) {
    AVFrame* converted_frame = nullptr;

    // Convert to BGR24 format if necessary
    if (frame->format != AV_PIX_FMT_BGR24) {
        converted_frame = convert_avframe_pix_fmt(frame, AV_PIX_FMT_BGR24);
        if (!converted_frame) {
            logger()->error("Failed to convert AVFrame to BGR24.");
            return ncnn::Mat();
        }
    } else {
        // If the frame is already in BGR24, use it directly
        converted_frame = frame;
    }

    // Allocate a new ncnn::Mat and copy the data
    int width = converted_frame->width;
    int height = converted_frame->height;
    ncnn::Mat ncnn_image = ncnn::Mat(width, height, static_cast<size_t>(3), 3);

    // Copy the pixel data from AVFrame to the new ncnn::Mat
    const uint8_t* src_data = converted_frame->data[0];
    const size_t row_bytes = static_cast<size_t>(width) * 3;
    const int linesize = converted_frame->linesize[0];

    // If source frame linesize exactly matches row bytes, copy all rows at once
    if (linesize == static_cast<int>(row_bytes)) {
        memcpy(ncnn_image.data, src_data, row_bytes * height);
    } else {
        for (int y = 0; y < height; y++) {
            uint8_t* dst_row = ncnn_image.row<uint8_t>(y);
            const uint8_t* src_row = src_data + y * linesize;
            memcpy(dst_row, src_row, row_bytes);
        }
    }

    // If we allocated a converted frame, free it
    if (converted_frame != frame) {
        av_frame_free(&converted_frame);
    }

    return ncnn_image;
}

// Convert ncnn::Mat to AVFrame with a specified pixel format
[[gnu::target_clones("arch=x86-64-v4", "arch=x86-64-v3", "default")]]
AVFrame* ncnn_mat_to_avframe(const ncnn::Mat& mat, AVPixelFormat pix_fmt) {
    int ret;

    // Allocate destination AVFrame
    AVFrame* dst_frame = av_frame_alloc();
    if (!dst_frame) {
        logger()->error("Failed to allocate destination AVFrame.");
        return nullptr;
    }

    dst_frame->format = pix_fmt;
    dst_frame->width = mat.w;
    dst_frame->height = mat.h;

    // Allocate memory for the frame buffer
    if (av_frame_get_buffer(dst_frame, 32) < 0) {
        logger()->error("Failed to allocate memory for destination AVFrame.");
        av_frame_free(&dst_frame);
        return nullptr;
    }

    const size_t row_bytes = static_cast<size_t>(mat.w) * 3;

    // Fast path: direct copy if destination is already BGR24
    if (pix_fmt == AV_PIX_FMT_BGR24) {
        if (dst_frame->linesize[0] == static_cast<int>(row_bytes)) {
            memcpy(dst_frame->data[0], mat.data, row_bytes * mat.h);
        } else {
            for (int y = 0; y < mat.h; y++) {
                uint8_t* dst_row = dst_frame->data[0] + y * dst_frame->linesize[0];
                const uint8_t* src_row = mat.row<const uint8_t>(y);
                memcpy(dst_row, src_row, row_bytes);
            }
        }
        return dst_frame;
    }

    // Check if mat has contiguous rows
    bool is_contiguous = (mat.h <= 1) ||
        (mat.row<const uint8_t>(1) == mat.row<const uint8_t>(0) + row_bytes);

    tl_mat_sws_ctx.ctx = sws_getCachedContext(
        tl_mat_sws_ctx.ctx,
        mat.w,
        mat.h,
        AV_PIX_FMT_BGR24,
        dst_frame->width,
        dst_frame->height,
        pix_fmt,
        SWS_FAST_BILINEAR,
        nullptr,
        nullptr,
        nullptr
    );

    if (tl_mat_sws_ctx.ctx == nullptr) {
        logger()->error("Failed to initialize swscale context.");
        av_frame_free(&dst_frame);
        return nullptr;
    }

    if (is_contiguous) {
        // Zero-copy: Pass ncnn::Mat data directly to sws_scale without intermediate AVFrame allocation
        const uint8_t* src_slices[4] = { mat.row<const uint8_t>(0), nullptr, nullptr, nullptr };
        int src_strides[4] = { static_cast<int>(row_bytes), 0, 0, 0 };

        ret = sws_scale(
            tl_mat_sws_ctx.ctx,
            src_slices,
            src_strides,
            0,
            mat.h,
            dst_frame->data,
            dst_frame->linesize
        );
    } else {
        // Fallback for non-contiguous rows
        AVFrame* bgr_frame = av_frame_alloc();
        if (!bgr_frame) {
            logger()->error("Failed to allocate intermediate BGR AVFrame.");
            av_frame_free(&dst_frame);
            return nullptr;
        }

        bgr_frame->format = AV_PIX_FMT_BGR24;
        bgr_frame->width = mat.w;
        bgr_frame->height = mat.h;

        if (av_frame_get_buffer(bgr_frame, 32) < 0) {
            logger()->error("Failed to allocate memory for BGR AVFrame.");
            av_frame_free(&dst_frame);
            av_frame_free(&bgr_frame);
            return nullptr;
        }

        for (int y = 0; y < mat.h; y++) {
            uint8_t* dst_row = bgr_frame->data[0] + y * bgr_frame->linesize[0];
            const uint8_t* src_row = mat.row<const uint8_t>(y);
            memcpy(dst_row, src_row, row_bytes);
        }

        ret = sws_scale(
            tl_mat_sws_ctx.ctx,
            bgr_frame->data,
            bgr_frame->linesize,
            0,
            bgr_frame->height,
            dst_frame->data,
            dst_frame->linesize
        );

        av_frame_free(&bgr_frame);
    }

    if (ret != dst_frame->height) {
        logger()->error("Failed to convert BGR to destination pixel format.");
        av_frame_free(&dst_frame);
        return nullptr;
    }

    return dst_frame;
}

}  // namespace conversions
}  // namespace video2x

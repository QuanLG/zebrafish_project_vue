import request from './request'

export function uploadZip(file) {
    const formData = new FormData()
    formData.append('zip_file', file)
    return request({
        url: '/ros/upload/',
        method: 'post',
        data: formData,
        headers: {
            'Content-Type': 'multipart/form-data'
        }
    })
}

export function selectFolder(taskId, folders) {
    return request({
        url: '/ros/folders/',
        method: 'post',
        data: {
            task_id: taskId,
            folders: folders
        }
    })
}

export function analyzeSingle(taskId, video, threshold) {
    return request({
        url: '/ros/analyze-single/',
        method: 'post',
        data: {
            task_id: taskId,
            video: video,
            threshold: threshold
        }
    })
}

export function analyzeBatch(taskId, threshold) {
    return request({
        url: '/ros/analyze-batch/',
        method: 'post',
        data: {
            task_id: taskId,
            threshold: threshold
        }
    })
}

export function downloadResults(taskId) {
    return request({
        url: '/ros/download/',
        method: 'post',
        data: {
            task_id: taskId
        }
    })
}

interface ConfirmDialogProps{
    title: string
    message: string 
    confirmText: string
    cancelText: string
    onConfirm: () => void
    onCancel: () => void
}

export function ConfirmDialog({
    title, 
    message,
    confirmText,
    cancelText,
    onCancel,
    onConfirm
}: ConfirmDialogProps
){
    return (
        <div className="modal-overlay" onClick={onCancel}>
            <div className="modal-box" onClick={(e) => e.stopPropagation()}>
                <h3>{title}</h3>
                <p>{message}</p>

                <div>
                    <div style={{display: 'flex', gap: '10px', marginTop: '16px'}}>
                    <button type="button" onClick ={onCancel} className="setup-btn" style={{flex: 1, padding: '12px'}}> {cancelText} </button>
                    <button type="button" onClick={onConfirm} className="btn-confirma" style={{flex: 1, padding: '12px', marginTop: 0}}>{confirmText}</button>
                    </div>
                </div>
            </div>
        </div>
    )
}
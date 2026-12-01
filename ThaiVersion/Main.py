"""Thai entry point for Cer3erusCompressVideo."""

import sys
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
PROGRAM_DIR = (
    SCRIPT_DIR.parent
    if SCRIPT_DIR.name.lower() == "thaiversion"
    else SCRIPT_DIR
)
sys.path.insert(0, str(PROGRAM_DIR))

from Core import main as run_program


THAI_MESSAGES = {
    "title": "Cer3erusCompressVideo - โปรแกรมบีบอัดวิดีโอ",
    "usage": "วิธีใช้: ลากไฟล์วิดีโอหนึ่งไฟล์หรือหลายไฟล์มาวางบน Shortcut หรือส่งพาธไฟล์เข้ามา",
    "example": 'ตัวอย่าง: run.bat "D:\\Videos\\clip.mp4"',
    "check_usage": "ใช้ --check เพื่อตรวจสอบว่า HandBrakeCLI พร้อมใช้งาน",
    "searching_handbrake": "กำลังค้นหา HandBrakeCLI ใน PATH, Registry และโฟลเดอร์ติดตั้ง...",
    "handbrake_found": "พบ HandBrakeCLI: {path}",
    "handbrake_not_found": (
        "ไม่พบ HandBrakeCLI กรุณาวางไฟล์ไว้ที่ {path} หรือเพิ่มตำแหน่งไฟล์ลงใน PATH"
    ),
    "check_ok": "พบ HandBrakeCLI และพร้อมใช้งานที่ {path}",
    "output_location": "ไฟล์ MP4 จะถูกบันทึกไว้ข้างไฟล์ต้นฉบับ โดยใช้ชื่อไฟล์ที่ไม่เขียนทับของเดิม",
    "input_missing": "ไม่พบไฟล์หรือพาธไม่ใช่ไฟล์: {path}",
    "input_duplicate": "ข้ามไฟล์ซ้ำ: {path}",
    "output_folder_unwritable": "ไม่สามารถเขียนผลลัพธ์ในโฟลเดอร์เดียวกับไฟล์ต้นฉบับได้: {path}",
    "no_valid_inputs": "ไม่พบไฟล์อินพุตที่ใช้งานได้",
    "recovered": "กู้คืนงานค้างจากรอบก่อน {count} ไฟล์",
    "checkpoint_invalid": "อ่าน checkpoint คิวก่อนหน้าไม่ได้: {error}",
    "checkpoint_remove_failed": "ลบไฟล์ผลลัพธ์ที่ค้างก่อนเริ่มใหม่ไม่ได้: {path} ({error})",
    "started": "[เริ่มแปลง] {name}",
    "overall": "\rเสร็จแล้ว {completed}/{total} | {percent:.1f}% | เหลือ {eta}",
    "encoder_fallback": "[ใช้ CPU แทน] NVENC แปลง {name} ไม่สำเร็จ กำลังลอง x265",
    "verified": "[ตรวจสอบ] กำลังตรวจไฟล์ผลลัพธ์: {name}",
    "quality_check": "[คุณภาพ] กำลังเปรียบเทียบวิดีโอต้นฉบับกับผลลัพธ์: {name}",
    "quality_score": "[คุณภาพ] {name}: SSIM {score:.4f}, {source_height}p -> {output_height}p",
    "quality_rejected": "[ปฏิเสธ] {name}: {reason} ลบผลลัพธ์และเก็บต้นฉบับไว้",
    "quality_check_failed": "[ตรวจคุณภาพไม่สำเร็จ] {name}: {error} ลบผลลัพธ์และเก็บต้นฉบับไว้",
    "queued_heading": "คิวที่รออยู่ ({count} ไฟล์):",
    "queue_prompt": "ลากหรือวางพาธไฟล์วิดีโอ แล้วกด Enter เพื่อเพิ่มเข้าคิว:",
    "queue_countdown": "คิวว่าง โปรแกรมจะปิดใน {seconds} วินาที — เพิ่มไฟล์เพื่อทำงานต่อได้",
    "queue_clear_instruction": "ต้องการล้างคิว? ปิดหน้าต่างนี้ก่อน แล้วรัน clear_pending_queue.bat ในโฟลเดอร์โปรแกรม",
    "queue_item_added": "[เข้าคิวแล้ว] เพิ่ม {count} ไฟล์: {names}",
    "queue_input_invalid": "[อินพุต] ไม่พบไฟล์วิดีโอที่ใช้งานได้",
    "queue_duplicate": "[อินพุต] ไฟล์นี้อยู่ในคิวหรือทำไปแล้วในรอบนี้: {path}",
    "retry_queued": "[ลองซ้ำ] {name} ผิดพลาดในครั้งที่ {attempt}; ย้ายไปท้ายคิวแล้ว",
    "retry_exhausted": "[นำออกจากคิว] {name} ล้มเหลวครบ {attempts} ครั้งแล้ว",
    "retry_cleanup_failed": "[ลองซ้ำไม่ได้] ลบไฟล์ผลลัพธ์เดิมของ {name} ไม่สำเร็จ: {error}",
    "queue_more": "... และยังมีไฟล์รออีก {count} ไฟล์",
    "worker_idle": "มือที่ {worker}: ว่าง",
    "worker_active": "มือที่ {worker}: {name} {bar} {percent:5.1f}%",
    "queue_status": "เสร็จแล้ว {completed} | รอคิว {queued} | กำลังทำ {active}",
    "converted_deleted": "[สำเร็จ] {name}: ลดขนาด {percent:.1f}% และลบต้นฉบับแล้ว",
    "converted_kept": "[เก็บต้นฉบับ] {name}: ไฟล์ผลลัพธ์ไม่เล็กกว่าไฟล์เดิม",
    "skipped_not_smaller": "[ข้าม] {name}: ผลลัพธ์มีขนาดถึงต้นฉบับ จึงเก็บต้นฉบับไว้",
    "failed_output": "[ผิดพลาด] แปลงไม่สำเร็จหรือไฟล์ผลลัพธ์เสียหาย: {name} (เก็บต้นฉบับไว้)",
    "source_missing": "[ผิดพลาด] ไม่พบไฟล์ต้นฉบับก่อนตรวจสอบ: {name}",
    "all_done": "ประมวลผลไฟล์ในคิวครบแล้ว",
    "sound_missing": "ไม่พบไฟล์เสียงแจ้งเตือน: {path}",
    "sound_error": "เล่นเสียงแจ้งเตือนไม่สำเร็จ: {error}",
    "popup_error": "แสดงหน้าต่างแจ้งเตือนไม่สำเร็จ: {error}",
    "popup_title": "แปลงวิดีโอเสร็จแล้ว",
    "popup_text": "แปลงวิดีโอในคิวครบแล้ว\nไฟล์ MP4 จะอยู่ข้างไฟล์ต้นฉบับ\n\nหน้าต่างจะปิดใน 10 วินาที",
    "error": "[ผิดพลาด] {error}",
    "warning": "[คำเตือน] {message}",
}


if __name__ == "__main__":
    sys.exit(run_program(THAI_MESSAGES))

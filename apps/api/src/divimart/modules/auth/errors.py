from divimart.core.errors import ApiError


class OtpRateLimited(ApiError):
    status, code = 429, "otp_rate_limited"
    title_en = "Too many codes requested. Please wait and try again."
    title_te = "చాలా కోడ్‌లు అడిగారు. కాసేపు ఆగి మళ్లీ ప్రయత్నించండి."


class OtpInvalid(ApiError):
    status, code = 400, "otp_invalid"
    title_en = "That code isn't right. Please check the SMS and try again."
    title_te = "కోడ్ సరిగ్గా లేదు. SMS చూసి మళ్లీ ప్రయత్నించండి."


class OtpExpired(ApiError):
    status, code = 400, "otp_expired"
    title_en = "That code has expired. Please ask for a new one."
    title_te = "కోడ్ గడువు ముగిసింది. కొత్తది అడగండి."


class VerificationExpired(ApiError):
    status, code = 400, "verification_expired"
    title_en = "Please verify your number again."
    title_te = "మీ నంబర్‌ను మళ్లీ ధృవీకరించండి."


class WeakPassword(ApiError):
    status, code = 422, "weak_password"
    title_en = "That password is too easy to guess. Please choose another."
    title_te = "ఈ పాస్‌వర్డ్‌ను సులభంగా ఊహించవచ్చు. మరొకటి ఎంచుకోండి."


class AlreadyRegistered(ApiError):
    status, code = 409, "already_registered"
    title_en = "This number already has an account. Please log in."
    title_te = "ఈ నంబర్‌కు ఇప్పటికే ఖాతా ఉంది. లాగిన్ అవ్వండి."


class LoginFailed(ApiError):
    status, code = 401, "login_failed"
    title_en = "Mobile number or password is wrong."
    title_te = "మొబైల్ నంబర్ లేదా పాస్‌వర్డ్ తప్పు."


class LoginLocked(ApiError):
    status, code = 429, "login_locked"
    title_en = "Too many wrong tries. Please wait 15 minutes or reset your password."
    title_te = "చాలాసార్లు తప్పుగా ప్రయత్నించారు. 15 నిమిషాలు ఆగండి లేదా పాస్‌వర్డ్ మార్చుకోండి."


class WrongPassword(ApiError):
    status, code = 403, "wrong_password"
    title_en = "That password is not right."
    title_te = "ఆ పాస్‌వర్డ్ సరైనది కాదు."

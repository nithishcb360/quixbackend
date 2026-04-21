class ErrorMessage:
    # General Errors
    INTERNAL_SERVER_ERROR = (
        "Something went wrong. Please contact the administrator for assistance."
    )
    CONNECTION_ERROR = (
        "Connection Error. Please check your internet connection and try again later."
    )
    UNAUTHORIZED_ERROR = (
        "Unauthorized: Authentication credentials were not provided or are invalid."
    )
    NOT_ACCEPTABLE_406 = (
        "Not Acceptable: The server cannot generate content in the requested format."
    )
    UNSUPPORTED_MEDIA_TYPE_415 = "Unsupported Media Type: The media type of the request is not supported by the server."

    # Authentication Errors
    INVALID_CREDENTIALS = "Unable to log in with the provided credentials. Please check your username and password."
    PASSWORD_NOT_MATCH = "Password mismatch. Please ensure both password fields match."
    OLD_PASS_NOT_CORRECT = "Old password is incorrect. Please provide the correct one."
    TOKEN_NOT_EXIST = "Authentication token does not exist. Please re-login."

    # Validation and ID Errors
    INVALID_ID = (
        "The provided ID does not exist or is invalid. Please check and try again."
    )
    INVALID_EMAIL_ID = (
        "Invalid email address provided. Please provide a valid email address."
    )

    # Authorization and Permissions
    ACCESS_DENIED = "Access Denied: You do not have permission to perform this action."
    FY_NOT_SET = "Financial Year is not configured. Please configure the financial year to proceed."

    # Miscellaneous Errors
    ITEM_NOT_FOUND = "Item not found. Please verify the item details and try again."
    INSUFFICIENT_BALANCE = "Insufficient balance to complete this operation. Please ensure you have enough funds."
    RESOURCE_NOT_FOUND = "Resource not found. Please verify the resource and try again."
    DUPLICATE_ENTRY = "Duplicate entry found. This record already exists in the system."

    # Payment Errors
    PAYMENT_FAILED = "Payment failed. Please verify your payment details and try again."
    PAYMENT_PENDING = "Your payment is still pending. Please check back later."

    # Success Messages (for completeness, in case of any success responses)
    OPERATION_SUCCESSFUL = "Operation completed successfully."
    PASSWORD_UPDATED = "Your password has been successfully updated."
    EMAIL_SENT = "Email has been sent successfully."
    ITEM_UPDATED = "Item details updated successfully."
    ITEM_DELETED = "Item has been deleted successfully."

    # MFA
    INVALID_BACKUP_TOKEN = "Invalid backup token."
    INVALID_MFA_TOKEN = "Invalid token."
    MFA_BACKUP_NOT_SET_UP = "2FA backup not set up."
    VALIDATION_ERROR = "Validation Error."
    INVALID_OTP = "Invalid OTP."
    OTP_HAS_EXPIRED = "OTP has expired."

    USER_DOES_NOT_EXIST = "User does not exist."
    PROJECT_DOESNOT_EXIST="Oops! It seems like the project you're looking for doesn't exist. Please check the project ID and try again."
    TESTCASE_DOESNOT_EXIST="Oops! It seems like the testcase you're looking for doesn't exist. Please check the test ID and try again."
    TENANT_VALIDATION = "Oops! It looks like you don't have access to this tenant. Please check your credentials or contact support if you believe this is an error."
    UNABLE_TO_PROCESS = "We're unable to process your request right now. Please try again later."


class SuccessMessage:
    # Mfa
    MFA_DEVICE_DELETED = "MFA device deleted successfully. Please log in again."
    DATA_RETRIEVED_SUCCESSFULLY = "Data retrieved successfully."
    MFA_STATIC_VALIDATION_SUCCESSFUL = (
        "Validation successful. Please register your new device."
    )

    LOGIN_SUCCESSFUL = "Login successful."
    PASSWORD_CHANGE_SUCCESSFUL = "Password Change Successful!"
    PASSWORD_RESET_SUCCESSFUL = "Password Reset Successful!."
    OTP_VALIDATED_SUCCESSFULLY = "OTP validated successfully."
    OTP_SENT_SUCCESSFULLY = "OTP has been sent successfully to your Email."
    USER_LOGGED_OUT_SUCCESSFULLY = "User logged out successfully."
    MFA_SUCCESSFULLY_COMPLETED = (
        "Multi-Factor Authentication (MFA) successfully completed."
    )

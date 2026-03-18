# FLOW_ID: TC_09_GUEST_CHECKOUT
Description: Verify guest user can complete checkout process successfully.

## STEP 1: ADD_TO_CART STAGE
- Target URL: User is at https://demo.testarchitect.com/shop/
- Action: `click` | Target: Add to Cart link

## STEP 2: CHECKOUT STAGE
- Target URL: User is at https://demo.testarchitect.com/cart/
- Action: `click` | Target: Proceed to Checkout button

## STEP 3: PAYMENT STAGE
- Target URL: User is at https://demo.testarchitect.com/checkout/
- Action: `fill` | Target: Billing First name input | Value: "Giang"
- Action: `fill` | Target: Billing Last name input | Value: "Nguyen"
- Action: `fill` | Target: Billing Address input | Value: "36 Tran Quoc Toan"
- Action: `fill` | Target: Billing City input | Value: "Da Nang"
- Action: `fill` | Target: Billing Postcode input | Value: "50000"
- Action: `fill` | Target: Billing Phone input | Value: "0919999999"
- Action: `fill` | Target: Billing Email input | Value: "giang.hai.nguyen@agest.vn"
- Action: `select` | Target: Payment method option | Value: "Check payments"
- Action: `click` | Target: Place Order button

## STEP 4: VERIFICATION STAGE
- Action: `verify` | Target: Order success message is displayed
- Action: `verify` | Target: Order confirmation page is displayed
- Action: `verify` | Target: Order number is generated
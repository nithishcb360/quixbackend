function fn() {
	var auth = karate.get('auth');
  	var header = karate.get('headers');
  	var token_type = karate.get('auth.token_type');
  	var Authorize = ""
  	if (auth) {
  		if (token_type == "Bearer") {
  	 		
  			Authorize = "Bearer " + karate.get('token');
  		}
  		if (token_type == "Auth Token") {
  			
  			Authorize = "Token " + karate.get('token');
  		}
  	    return {   Authorization: Authorize    };
  	} 
  	if (header) {
  		
  	    return header;
  	} 
  else {
    return {};
  }
}